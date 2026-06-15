/*
  植管 - ESP32-S3 智能花盆增强固件 v2.4-HW479
  ============================================================
  已验证传感器配置（三传感器模式版）：
    - 土壤湿度：DFRobot SEN0193 电容式（ADC 模拟，GPIO5）
    - 温湿度：AHT20-F（I2C0 数字，SDA=GPIO16 SCL=GPIO17，地址 0x38）
    - 光照：BH1750FVI-TR（I2C1 数字，SDA=GPIO13 SCL=GPIO14，地址 0x23）
  上传前务必修改 config.h 中的：
    1. WiFi 名称和密码
    2. 后端服务器地址
    3. 土壤湿度校准值（SOIL_AIR_VALUE / SOIL_WATER_VALUE）
  依赖库（Arduino IDE 库管理器安装）：
  - ArduinoJson by Benoit Blanchon
  - (HW-479 使用PWM直连，无需NeoPixel库)
  - WiFi / HTTPClient / Wire（ESP32 核心内置）
*/

#include "config_hw479.h"   // 包含防护：#ifndef CONFIG_H / #define CONFIG_H / #endif
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Wire.h>

// ================== 全局变量 ==================
const char* ssid       = WIFI_SSID;
const char* password   = WIFI_PASSWORD;
const char* serverUrl  = SERVER_URL;

const char* deviceId   = DEVICE_ID;

// 本地历史数据（用于边缘计算干燥速率）
float soilHistory[HISTORY_LEN] = {0};
long  historyTimestamps[HISTORY_LEN] = {0};
int historyIndex = 0;
int historyCount = 0;

// 非阻塞水泵控制
bool pumpRunning = false;
unsigned long pumpStartTime = 0;
int pumpDurationMs = 0;
bool pendingPumpReport = false;    // 有待上报的浇水执行结果
int reportedPumpDuration = 0;      // 已执行浇水的持续时间（秒）

// 运行模式控制（由后端响应动态更新，首次启动默认连续运行）
bool useDeepSleep = false;
uint64_t sleepIntervalUs = SLEEP_INTERVAL_US;

// HW-479 RGB LED PWM 控制（3路PWM分别驱动R/G/B，见setup初始化）
// 滑动平均滤波缓冲区
float soilFilterBuf[FILTER_WINDOW] = {0};
int filterIdx = 0;
bool filterReady = false;

// 传感器状态
bool aht20Present = false;      // AHT20 温湿度
bool bh1750Present = false;     // BH1750 光照
bool aht20Initialized = false;

// 温湿度取缓存（避免重复 I2C 通信）
unsigned long lastTempHumRead = 0;
float cachedTemp = 25.0f;
float cachedHum = 60.0f;

// ================== LED 状态机 ==================
enum LedState { LED_GOOD, LED_ADVICE, LED_WATERING, LED_URGENT };
LedState currentLedState = LED_GOOD;
unsigned long ledBlinkStart = 0;
bool ledBlinkOn = false;

// ================== LED 颜色定义 ==================
// HW-479 使用 24位RGB整数值 (0xRRGGBB)，setLED内部解析为PWM占空比
#define COLOR_GREEN   0x00FF00u
#define COLOR_BLUE    0x0000FFu
#define COLOR_RED     0xFF0000u
#define COLOR_YELLOW  0xFFFF00u
#define COLOR_OFF     0x000000u

void setLED(uint32_t color) {
  uint8_t r = (color >> 16) & 0xFF;
  uint8_t g = (color >> 8)  & 0xFF;
  uint8_t b = color         & 0xFF;
  ledcWrite(LED_PWM_CH_R, r);
  ledcWrite(LED_PWM_CH_G, g);
  ledcWrite(LED_PWM_CH_B, b);
}
void blinkLED(uint32_t color, int times, int delayMs) {
  for (int i = 0; i < times; i++) {
    setLED(color);
    delay(delayMs);
    setLED(COLOR_OFF);
    delay(delayMs);
  }
}

// ================== 状态指示灯控制 ==================
// 根据系统状态设置LED颜色，带呼吸/闪烁效果
void updateStatusLED() {
  unsigned long now = millis();
  
  switch (currentLedState) {
    case LED_GOOD:
      // 绿色常亮
      setLED(COLOR_GREEN);
      break;
      
    case LED_ADVICE:
      // 黄色常亮，提示需要浇水
      setLED(COLOR_YELLOW);
      break;
      
    case LED_WATERING:
      // 蓝色快闪（200ms间隔），表示正在浇水
      if (now - ledBlinkStart >= 200) {
        ledBlinkStart = now;
        ledBlinkOn = !ledBlinkOn;
        setLED(ledBlinkOn ? COLOR_BLUE : COLOR_OFF);
      }
      break;
      
    case LED_URGENT:
      // 红色常亮，紧急警告
      setLED(COLOR_RED);
      break;
  }
}

void setLedState(LedState state) {
  if (currentLedState != state) {
    currentLedState = state;
    ledBlinkStart = millis();
    ledBlinkOn = true;
    Serial.printf("[LED] 状态切换: %d\n", state);
  }
}

// ================== I2C 工具函数 ==================
bool i2cDeviceExists(TwoWire &wire, uint8_t addr) {
  wire.beginTransmission(addr);
  return (wire.endTransmission() == 0);
}

void scanI2CDevices(TwoWire &wire, const char* busName) {
  Serial.printf("\n[I2C] 扫描 %s 总线设备...\n", busName);
  int nDevices = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    if (i2cDeviceExists(wire, addr)) {
      Serial.printf("[I2C] 发现设备: 0x%02X\n", addr);
      nDevices++;
    }
  }
  if (nDevices == 0) {
    Serial.printf("[I2C] ⚠️ %s 未找到任何 I2C 设备！请检查接线。\n", busName);
  } else {
    Serial.printf("[I2C] %s 共发现 %d 个设备\n", busName, nDevices);
  }
}

// ================== 传感器初始化 ==================
void initSensors() {
  // 初始化 AHT20 的 I2C 总线（第一路硬件 I2C）
  Wire.begin(PIN_AHT20_SDA, PIN_AHT20_SCL);
  Serial.printf("[I2C-AHT20] SDA=GPIO%d, SCL=GPIO%d\n", PIN_AHT20_SDA, PIN_AHT20_SCL);
  
  // 初始化 BH1750 的 I2C 总线（第二路硬件 I2C）
  Wire1.begin(PIN_BH1750_SDA, PIN_BH1750_SCL);
  Serial.printf("[I2C-BH1750] SDA=GPIO%d, SCL=GPIO%d\n", PIN_BH1750_SDA, PIN_BH1750_SCL);
  
  delay(100);

  scanI2CDevices(Wire, "AHT20");
  scanI2CDevices(Wire1, "BH1750");

  // 检测 AHT20
  if (i2cDeviceExists(Wire, ADDR_AHT20)) {
    aht20Present = true;
    Serial.println("[Sensor] ✓ AHT20 温湿度传感器已识别 (0x38)");
  } else {
    Serial.println("[Sensor] ⚠️ 未找到 AHT20，温湿度将使用默认值");
  }

  // 检测 BH1750（支持两种地址）
  if (i2cDeviceExists(Wire1, ADDR_BH1750)) {
    bh1750Present = true;
    Serial.println("[Sensor] ✓ BH1750 光照传感器已识别 (0x23)");
    // 初始化：上电 + 连续高分辨率模式
    Wire1.beginTransmission(ADDR_BH1750);
    Wire1.write(0x01); // Power ON
    Wire1.endTransmission();
    delay(10);
    Wire1.beginTransmission(ADDR_BH1750);
    Wire1.write(0x10); // Continuous H-Resolution Mode
    Wire1.endTransmission();
  } else if (i2cDeviceExists(Wire1, ADDR_BH1750_ALT)) {
    bh1750Present = true;
    Serial.println("[Sensor] ✓ BH1750 光照传感器已识别 (0x5C)");
    Wire1.beginTransmission(ADDR_BH1750_ALT);
    Wire1.write(0x01);
    Wire1.endTransmission();
    delay(10);
    Wire1.beginTransmission(ADDR_BH1750_ALT);
    Wire1.write(0x10);
    Wire1.endTransmission();
  } else {
    Serial.println("[Sensor] ⚠️ 未找到 BH1750，光照将使用模拟值");
  }

  // 初始化土壤湿度 ADC
  pinMode(PIN_SOIL, INPUT);
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);  // 确保量程到 3.3V
  Serial.println("[Sensor] 土壤湿度 ADC 已就绪 (GPIO5, 12bit, 11dB attenuation)");
  Serial.printf("[Sensor] 校准值: 空气=%d, 水中=%d\n", SOIL_AIR_VALUE, SOIL_WATER_VALUE);
}

// ================== 网络诊断 ==================
void diagnoseNetwork() {
  Serial.println("\n========== 网络诊断 ==========");
  wl_status_t status = WiFi.status();
  Serial.print("[Diag] WiFi 状态: ");
  switch (status) {
    case WL_CONNECTED:    Serial.println("已连接"); break;
    case WL_NO_SSID_AVAIL:Serial.println("找不到热点"); break;
    case WL_CONNECT_FAILED:Serial.println("连接失败"); break;
    case WL_DISCONNECTED: Serial.println("已断开"); break;
    default:              Serial.println("未知"); break;
  }
  if (status == WL_CONNECTED) {
    Serial.println("[Diag] IP:  " + WiFi.localIP().toString());
    Serial.println("[Diag] RSSI: " + String(WiFi.RSSI()) + " dBm");
  }
  Serial.println("==============================\n");
}

// ================== Wi-Fi 连接 ==================
bool connectWiFi(int maxRetries = 3) {
  if (WiFi.status() == WL_CONNECTED) return true;
  Serial.println("[WiFi] 开始连接...");
  WiFi.mode(WIFI_STA);
  delay(100);
  WiFi.disconnect(false);   // false = 只断开，不擦除保存的 WiFi 配置
  delay(100);
  WiFi.setAutoReconnect(true);
  WiFi.persistent(true);
  Serial.print("[WiFi] SSID: "); Serial.println(ssid);
  WiFi.begin(ssid, password);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 30) {
    delay(1000); Serial.print("."); attempts++;
    if (attempts % 10 == 0) {
      Serial.println();
      Serial.print("[WiFi] 已尝试 " + String(attempts) + " 秒\n");
    }
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("[WiFi] 已连接，IP: " + WiFi.localIP().toString());
    Serial.printf("[WiFi] 信号强度 RSSI: %d dBm\n", WiFi.RSSI());
    return true;
  }
  Serial.println("[WiFi] 连接失败！状态: " + String(WiFi.status()));
  return false;
}

// ================== Ping 后端测试 ==================
bool testPing() {
  if (WiFi.status() != WL_CONNECTED) return false;
  String pingUrl = String(serverUrl);
  pingUrl.replace("/api/data", "/api/ping");

  HTTPClient http;
  http.begin(pingUrl.c_str());
  http.setTimeout(8000);
  int code = http.GET();
  String body = http.getString();
  http.end();

  if (code == 200) {
    Serial.println("[Ping] ✓ 后端连通！" + body);
    blinkLED(COLOR_GREEN, 2, 200);
    return true;
  }
  Serial.printf("[Ping] ✗ 后端不通，code=%d\n", code);
  blinkLED(COLOR_RED, 3, 200);
  return false;
}

// ================== 传感器读取 ==================
float randomFloat(float minVal, float maxVal) {
  return minVal + (float)(random(0, 10000)) / 10000.0f * (maxVal - minVal);
}

float readSoilMoisture() {
  int adc = analogRead(PIN_SOIL);
  float pct = 100.0f * (float)(SOIL_AIR_VALUE - adc) / (float)(SOIL_AIR_VALUE - SOIL_WATER_VALUE);
  if (pct < 0.0f) pct = 0.0f;
  if (pct > 100.0f) pct = 100.0f;
  Serial.printf("[Soil] ADC=%d -> %.1f%%\n", adc, pct);

  soilFilterBuf[filterIdx] = pct;
  filterIdx = (filterIdx + 1) % FILTER_WINDOW;
  if (filterIdx == 0) filterReady = true;
  if (!filterReady) return pct;

  float sum = 0;
  for (int i = 0; i < FILTER_WINDOW; i++) sum += soilFilterBuf[i];
  return sum / FILTER_WINDOW;
}

// AHT20 初始化
bool initAHT20() {
  delay(40);
  Wire.beginTransmission(ADDR_AHT20);
  Wire.write(0xBE);
  Wire.write(0x08);
  Wire.write(0x00);
  uint8_t err = Wire.endTransmission();
  delay(10);
  return (err == 0);
}

// AHT20 读取
bool readAHT20(float &temp, float &hum) {
  if (!aht20Initialized) {
    aht20Initialized = initAHT20();
    if (!aht20Initialized) return false;
    delay(100);
  }
  Wire.beginTransmission(ADDR_AHT20);
  Wire.write(0xAC);
  Wire.write(0x33);
  Wire.write(0x00);
  Wire.endTransmission();
  delay(80);

  uint8_t data[6];
  Wire.requestFrom(ADDR_AHT20, 6);
  for (int i = 0; i < 6; i++) {
    if (Wire.available()) data[i] = Wire.read();
    else return false;
  }

  if (data[0] & 0x80) { // 设备忙，返回缓存值
    temp = cachedTemp; hum = cachedHum;
    return true;
  }

  uint32_t hRaw = ((uint32_t)data[1] << 12) | ((uint32_t)data[2] << 4) | (data[3] >> 4);
  uint32_t tRaw = ((uint32_t)(data[3] & 0x0F) << 16) | ((uint32_t)data[4] << 8) | data[5];

  hum  = (float)hRaw * 100.0f / 1048576.0f;
  temp = ((float)tRaw * 200.0f / 1048576.0f) - 50.0f;

  // 应用软校准（config.h 中可配置）
  temp = temp + TEMP_CAL_OFFSET;
  hum  = (hum + HUM_CAL_OFFSET) * HUM_CAL_FACTOR;
  if (hum < 0.0f) hum = 0.0f;
  if (hum > 100.0f) hum = 100.0f;

  cachedTemp = temp;
  cachedHum = hum;
  return true;
}

// 带缓存的温湿度读取
bool readTempHumCached(float &temp, float &hum) {
  unsigned long now = millis();
  if (now - lastTempHumRead < 2000 && lastTempHumRead > 0) {
    temp = cachedTemp; hum = cachedHum;
    return true;
  }
  bool ok = readAHT20(temp, hum);
  if (ok) { cachedTemp = temp; cachedHum = hum; lastTempHumRead = now; }
  return ok;
}

float readTemperature() {
  float temp = 25.0f, hum = 60.0f;
  if (aht20Present && readTempHumCached(temp, hum)) {
    Serial.printf("[Temp] %.1f C\n", temp);
    return temp;
  }
  Serial.println("[Temp] 读取失败，使用默认 25.0C");
  return 25.0f;
}

float readHumidity() {
  float temp = 25.0f, hum = 60.0f;
  if (aht20Present && readTempHumCached(temp, hum)) {
    Serial.printf("[Hum]  %.1f %%\n", hum);
    return hum;
  }
  Serial.println("[Hum]  读取失败，使用默认 60.0%");
  return 60.0f;
}

// BH1750 读取（使用第二路 I2C）
float readBH1750() {
  uint8_t addr = i2cDeviceExists(Wire1, ADDR_BH1750) ? ADDR_BH1750 : ADDR_BH1750_ALT;
  Wire1.requestFrom(addr, (uint8_t)2);
  if (Wire1.available() < 2) return -1.0f;
  uint16_t raw = (Wire1.read() << 8) | Wire1.read();
  float lux = raw / 1.2f;
  // 应用光照软校准（补偿玻璃遮挡等）
  lux = lux * LIGHT_CAL_FACTOR;
  return lux;
}

float readLight() {
  float lux = 0.0f;
  if (bh1750Present) {
    lux = readBH1750();
  } else {
    int hour = (millis() / 60000) % 1440 / 60;
    float base = 0;
    if (hour >= 6 && hour <= 18) {
      base = 500.0f + 300.0f * sin((hour - 6) * PI / 12.0f);
    }
    lux = base + randomFloat(-50.0f, 50.0f);
  }
  if (lux < 0) lux = 0;
  Serial.printf("[Light] %.1f lux\n", lux);
  return lux;
}

// ================== 边缘计算：干燥速率 ==================
float calcDryRate() {
  if (historyCount < 2) return 0.0f;
  int oldestIdx = (historyIndex - historyCount + HISTORY_LEN) % HISTORY_LEN;
  int latestIdx = (historyIndex - 1 + HISTORY_LEN) % HISTORY_LEN;
  float deltaSoil = soilHistory[oldestIdx] - soilHistory[latestIdx];
  long deltaTime = historyTimestamps[latestIdx] - historyTimestamps[oldestIdx];
  if (deltaTime <= 0) return 0.0f;
  return -(deltaSoil / (deltaTime / 86400.0f));
}

// ================== 数据上传 ==================
// updateLedOnError: 为 false 时，HTTP/JSON 错误不覆盖当前 LED 状态（用于浇水后的上报）
void uploadData(bool updateLedOnError = true) {
  if (WiFi.status() != WL_CONNECTED) {
    if (!connectWiFi(2)) {
      if (updateLedOnError) setLedState(LED_URGENT);
      return;
    }
  }

  float soil = readSoilMoisture();
  float temp = readTemperature();
  float hum  = readHumidity();
  float light = readLight();

  soilHistory[historyIndex] = soil;
  historyTimestamps[historyIndex] = millis() / 1000;
  historyIndex = (historyIndex + 1) % HISTORY_LEN;
  if (historyCount < HISTORY_LEN) historyCount++;

  float dryRate = calcDryRate();
  int battery = 78 + random(-2, 3);
  
  // 根据LED状态机确定上报的状态名称
  const char* ledStatus;
  switch (currentLedState) {
    case LED_WATERING: ledStatus = "blue"; break;
    case LED_URGENT:   ledStatus = "red"; break;
    case LED_ADVICE:   ledStatus = "yellow"; break;
    case LED_GOOD:
    default:           ledStatus = "green"; break;
  }

  StaticJsonDocument<1024> doc;
  doc["soil_moisture"] = round(soil * 10) / 10.0f;
  doc["temperature"]   = round(temp * 10) / 10.0f;
  doc["humidity"]      = round(hum * 10) / 10.0f;
  doc["light"]         = round(light * 10) / 10.0f;
  doc["dry_rate"]      = round(dryRate * 100) / 100.0f;
  doc["battery"]       = battery;
  doc["led_status"]    = ledStatus;
  doc["device_id"]     = deviceId;
  // 上报已执行的浇水结果
  bool hasPumpReport = pendingPumpReport;  // 保存状态，用于延迟清除
  if (pendingPumpReport) {
    doc["pump_executed"] = true;
    doc["pump_duration"] = reportedPumpDuration;
    // pendingPumpReport 不再此处清除，改在 HTTP 成功确认后清除
    Serial.printf("[HTTP] 上报浇水结果: duration=%d秒\n", reportedPumpDuration);
  }

  String payload;
  serializeJson(doc, payload);
  Serial.println("[HTTP] POST -> " + String(serverUrl));
  Serial.println("[HTTP] Payload: " + payload);

  // ========== 带重试的 HTTP POST ==========
  int httpCode = 0;
  String response;
  bool requestOK = false;

  for (int attempt = 0; attempt <= 2; attempt++) {
    if (attempt > 0) {
      Serial.printf("[HTTP] 第 %d 次重试... (RSSI=%d)\n", attempt, WiFi.RSSI());
      delay(2000);
      if (WiFi.status() != WL_CONNECTED) {
        if (!connectWiFi(1)) break;
      }
    }

    HTTPClient http;
    http.begin(serverUrl);
    http.addHeader("Content-Type", "application/json");
    http.setTimeout(30000);  // 延长到 30 秒，避免后端处理慢导致超时
    httpCode = http.POST(payload);

    if (httpCode > 0) {
      response = http.getString();
      http.end();
      requestOK = true;
      break;
    }

    Serial.printf("[HTTP] POST 失败，code=%d (尝试 %d/3, RSSI=%d)\n",
                  httpCode, attempt + 1, WiFi.RSSI());
    http.end();
  }
  // =======================================

  if (requestOK) {
    Serial.printf("[HTTP] Response code: %d\n", httpCode);
    Serial.println("[HTTP] Response: " + response);

    // 只有 HTTP 成功响应后才确认上报成功，清除 pendingPumpReport
    if (hasPumpReport) {
      pendingPumpReport = false;
      Serial.println("[HTTP] 浇水结果上报成功");
    }

    StaticJsonDocument<4096> respDoc;
    DeserializationError respErr = deserializeJson(respDoc, response);
    if (!respErr && respDoc.containsKey("command")) {
      JsonObject cmd = respDoc["command"];
      bool needWater = cmd["water"] | false;
      int duration = cmd["pump_duration"] | 0;
      if (needWater && duration > 0) {
        Serial.printf("[PUMP] 云端建议浇水 %d 秒\n", duration);
        startPump(duration);
      } else {
        Serial.println("[PUMP] 无需浇水");
      }
      // LED 状态反馈（优先使用服务器返回的 led_status）
      // ⚠️ 关键修复：led_status 在 command 对象内部，不是根级别
      const char* serverLed = cmd["led_status"] | "green";
      Serial.printf("[LED] 后端命令: led_status=%s, pumpRunning=%d\n", serverLed, pumpRunning);
      if (pumpRunning) {
        setLedState(LED_WATERING);  // 蓝色快闪 - 正在浇水
      } else if (strcmp(serverLed, "blue") == 0) {
        setLedState(LED_WATERING);  // 蓝色常亮 - 建议浇水（等待执行）
      } else if (strcmp(serverLed, "yellow") == 0) {
        setLedState(LED_ADVICE);    // 黄色 - 建议浇水/模拟干燥
      } else if (strcmp(serverLed, "red") == 0) {
        setLedState(LED_URGENT);    // 红色 - 离线/紧急
      } else {
        setLedState(LED_GOOD);      // 绿色常亮 - 状态良好/模拟湿润
      }
    } else {
      Serial.printf("[HTTP] 响应解析失败: err=%d, hasCommand=%d\n", (int)respErr.code(), respDoc.containsKey("command"));
      if (updateLedOnError) setLedState(LED_URGENT);
    }

    // 读取后端下发的运行模式（run_mode 在根级别，不在 command 内）
    if (!respErr && respDoc.containsKey("run_mode")) {
      const char* mode = respDoc["run_mode"] | DEFAULT_RUN_MODE;
      if (strcmp(mode, "continuous") == 0) {
        if (useDeepSleep) {
          useDeepSleep = false;
          Serial.println("[RunMode] 切换为连续运行模式");
        }
      } else {
        if (!useDeepSleep) {
          useDeepSleep = true;
          Serial.println("[RunMode] 切换为间隔唤醒模式");
        }
      }
      // 读取自定义间隔
      if (respDoc.containsKey("sleep_interval_us")) {
        sleepIntervalUs = respDoc["sleep_interval_us"] | SLEEP_INTERVAL_US;
        Serial.printf("[RunMode] 唤醒间隔: %llu 微秒 (%.1f 小时)\n",
                      sleepIntervalUs, sleepIntervalUs / 3600000000.0);
      }
    }
  } else {
    Serial.printf("[HTTP] 最终失败，code=%d (已重试 3 次，RSSI=%d)\n", httpCode, WiFi.RSSI());
    if (updateLedOnError) {
      setLedState(LED_URGENT);
    } else {
      // 浇水后上报失败，fallback 为绿色（安全状态）
      setLedState(LED_GOOD);
      Serial.println("[LED] 上报失败，fallback 为绿色");
    }
  }
}

// ================== 水泵控制 ==================
void startPump(int seconds) {
  if (seconds <= 0) return;
  // 硬保护：限制最大运行时间
  if (seconds > PUMP_MAX_SECONDS) {
    Serial.printf("[PUMP] 请求时间 %d 秒超过上限，限制为 %d 秒\n", seconds, PUMP_MAX_SECONDS);
    seconds = PUMP_MAX_SECONDS;
  }
  // 确保先关闭再开启（防止重复触发）
  digitalWrite(PIN_PUMP, LOW);
  delay(100);
  pumpDurationMs = seconds * 1000;
  pumpStartTime = millis();
  pumpRunning = true;
  digitalWrite(PIN_PUMP, HIGH);
  Serial.printf("[PUMP] 开启水泵 %d 秒\n", seconds);
}

void updatePump() {
  if (!pumpRunning) return;
  if (millis() - pumpStartTime >= (unsigned long)pumpDurationMs) {
    digitalWrite(PIN_PUMP, LOW);
    pumpRunning = false;
    pendingPumpReport = true;
    reportedPumpDuration = pumpDurationMs / 1000;
    Serial.println("[PUMP] 关闭水泵，待上报执行结果");
  }
}

// ================== Deep Sleep ==================
void enterDeepSleep() {
  // Deep Sleep 前强制关闭水泵，确保安全
  if (pumpRunning) {
    digitalWrite(PIN_PUMP, LOW);
    pumpRunning = false;
    pendingPumpReport = true;
    reportedPumpDuration = pumpDurationMs / 1000;
    Serial.println("[PUMP] Deep Sleep 前强制关闭水泵，待上报");
  }
  Serial.printf("[Sleep] 进入 Deep Sleep，间隔 %llu 微秒 (%.1f 小时)...\n",
                sleepIntervalUs, sleepIntervalUs / 3600000000.0);
  Serial.flush();
  delay(100);
  setLED(COLOR_OFF);
  esp_sleep_enable_timer_wakeup(sleepIntervalUs);
  esp_deep_sleep_start();
}

// ================== 主程序 ==================
void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n====================================");
  Serial.println("  [植管] ESP32-S3 智能花盆 v2.4");
  Serial.println("  传感器: SEN0193 + AHT20 + BH1750");
  Serial.println("====================================");

  pinMode(PIN_PUMP, OUTPUT);
  digitalWrite(PIN_PUMP, LOW);

  // HW-479 PWM 初始化（3路独立PWM驱动R/G/B）
  ledcSetup(LED_PWM_CH_R, LED_PWM_FREQ, LED_PWM_RES);
  ledcAttachPin(PIN_LED_R, LED_PWM_CH_R);
  ledcSetup(LED_PWM_CH_G, LED_PWM_FREQ, LED_PWM_RES);
  ledcAttachPin(PIN_LED_G, LED_PWM_CH_G);
  ledcSetup(LED_PWM_CH_B, LED_PWM_FREQ, LED_PWM_RES);
  ledcAttachPin(PIN_LED_B, LED_PWM_CH_B);
  setLED(COLOR_YELLOW);

  initSensors();

  if (!connectWiFi(3)) {
    setLedState(LED_URGENT);
    updateStatusLED();
    delay(3000);
    if (useDeepSleep) enterDeepSleep();
  }

  // 降低 WiFi 发射功率以减少峰值电流（缓解锂电池供电不足导致的断线问题）
  WiFi.setTxPower(WIFI_TX_POWER);
  Serial.printf("[WiFi] 发射功率已设置为 %d (当前 RSSI: %d dBm)\n", WIFI_TX_POWER, WiFi.RSSI());

  diagnoseNetwork();
  bool pingOK = testPing();

  if (pingOK) {
    setLedState(LED_GOOD);
    updateStatusLED();
    Serial.println("[Main] 网络已就绪，开始正常工作");
  } else {
    setLedState(LED_URGENT);
    updateStatusLED();
    Serial.println("[Main] ⚠️ 后端不通，继续尝试上传");
    delay(2000);
    // 保持红色（设备报错），不切换到黄色
    updateStatusLED();
  }
  delay(500);
}

void loop() {
  uploadData();

  // 浇水期间维持LED闪烁状态
  unsigned long waitStart = millis();
  while (pumpRunning) {
    updatePump();
    updateStatusLED();  // 保持蓝色快闪
    delay(50);
    if (millis() - waitStart > (unsigned long)(pumpDurationMs + 2000)) {
      digitalWrite(PIN_PUMP, LOW);
      pumpRunning = false;
      pendingPumpReport = true;
      reportedPumpDuration = pumpDurationMs / 1000;
      break;
    }
  }

  // 浇水结束后：上报结果给后端，LED 颜色由后端 AI 建议决定
  if (pendingPumpReport) {
    Serial.println("[Main] 浇水完成，上报结果并等待后端 AI 建议");
    // 更新历史记录，让干燥速率计算包含浇水后的数据
    float soilNow = readSoilMoisture();
    soilHistory[historyIndex] = soilNow;
    historyTimestamps[historyIndex] = millis() / 1000;
    historyIndex = (historyIndex + 1) % HISTORY_LEN;
    if (historyCount < HISTORY_LEN) historyCount++;

    // 上报 pump_executed 和最新传感器数据
    // 后端响应成功 → 按 AI 建议设置 LED
    // 后端响应失败 → uploadData 内部 fallback 为绿色
    uploadData(false);
  }

  // 非浇水期间更新LED状态（如黄色慢闪）
  updateStatusLED();

  if (useDeepSleep) {
    enterDeepSleep();
  } else {
    Serial.println("[RunMode] 连续运行模式，等待下一次上传...");
    delay(UPLOAD_INTERVAL_MS);
  }
}
