/*
  叶绿体 - ESP32-P4 智能花盆主控固件 v3.0（框架版）
  ============================================================
  功能：
    - 多盆土壤湿度、温度、湿度、光照采集
    - 水位、电池电量监测
    - OLED 本地显示
    - 水泵、舵机遮光板、LED 补光灯控制
    - 摄像头拍照上传（规划中，已预留接口）
    - 通过 HTTP JSON 与后端通信

  依赖库：
    - ArduinoJson
    - Adafruit SSD1306 + Adafruit GFX（OLED，可选）
    - ESP32Servo（舵机，可选）
*/

#include "config_p4.h"
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <Wire.h>

// 可选库：根据实际硬件安装后取消注释
// #include <Adafruit_GFX.h>
// #include <Adafruit_SSD1306.h>
// #include <ESP32Servo.h>

// ================== 全局变量 ==================
const char* ssid = WIFI_SSID;
const char* password = WIFI_PASSWORD;
const char* serverUrl = SERVER_URL;
const char* serverCaptureUrl = SERVER_CAPTURE_URL;
const char* deviceId = DEVICE_ID;

// 多盆数据
struct PotData {
  int potId;
  float soilMoisture;
  bool pumpRunning;
  unsigned long pumpStartMs;
  int pumpDurationMs;
  float soilFilterBuf[FILTER_WINDOW];
  int filterIdx;
  bool filterReady;
};

PotData pots[MAX_POTS];

// 环境传感器
float currentTemp = 25.0f;
float currentHum = 60.0f;
float currentLight = 300.0f;
bool waterLevelLow = false;
float batteryVoltage = 4.0f;
int batteryPercent = 80;

// 执行器状态
int shadeAngle = 0;      // 0 ~ 180
bool lightOn = false;    // LED 补光灯
int lightBrightness = 0; // 0 ~ 255

// 运行模式
bool useDeepSleep = false;
uint64_t sleepIntervalUs = SLEEP_INTERVAL_US;
unsigned long lastUploadMs = 0;

// 状态 LED
enum LedState { LED_GOOD, LED_ADVICE, LED_WATERING, LED_URGENT, LED_OFFLINE };
LedState currentLedState = LED_GOOD;

// OLED 对象（可选）
// Adafruit_SSD1306 display(OLED_WIDTH, OLED_HEIGHT, &Wire, -1);
bool oledPresent = false;

// 舵机对象（可选）
// Servo shadeServo;
bool servoPresent = false;

// ================== 工具函数 ==================
void setRGB(uint32_t color) {
  uint8_t r = (color >> 16) & 0xFF;
  uint8_t g = (color >> 8) & 0xFF;
  uint8_t b = color & 0xFF;
  ledcWrite(LED_PWM_CH_R, r);
  ledcWrite(LED_PWM_CH_G, g);
  ledcWrite(LED_PWM_CH_B, b);
}

void updateStatusLED() {
  switch (currentLedState) {
    case LED_GOOD:    setRGB(0x00FF00); break;
    case LED_ADVICE:  setRGB(0xFFFF00); break;
    case LED_WATERING: setRGB(0x0000FF); break;
    case LED_URGENT:  setRGB(0xFF0000); break;
    case LED_OFFLINE: setRGB(0x808080); break;
  }
}

// ================== 传感器读取 ==================
float readSoilADC(int pin) {
  // 多次采样取平均，减少噪声
  long sum = 0;
  for (int i = 0; i < 10; i++) {
    sum += analogRead(pin);
    delay(2);
  }
  float adc = sum / 10.0f;

  // 映射为 0~100%：空气中 ADC 大（干），水中 ADC 小（湿）
  float pct = 100.0f * (SOIL_AIR_VALUE - adc) / (SOIL_AIR_VALUE - SOIL_WATER_VALUE);
  return constrain(pct, 0.0f, 100.0f);
}

void readAHT20(float &temp, float &hum) {
  // TODO: 实现 AHT20 读取
  // 占位：返回默认值 + 软校准
  temp = 25.0f + TEMP_CAL_OFFSET;
  hum = (60.0f + HUM_CAL_OFFSET) * HUM_CAL_FACTOR;
}

float readBH1750() {
  // TODO: 实现 BH1750 读取
  // 占位：返回默认值
  return 300.0f * LIGHT_CAL_FACTOR;
}

bool readWaterLevel() {
  // 低水位时浮球开关导通/断开，根据实际模块调整
  return digitalRead(PIN_WATER_LEVEL) == LOW;
}

float readBatteryVoltage() {
  int adc = analogRead(PIN_BATTERY);
  return adc * BAT_VOLT_FACTOR;
}

int voltageToPercent(float v) {
  if (v >= 4.2f) return 100;
  if (v <= 3.0f) return 0;
  return (int)((v - 3.0f) / 1.2f * 100.0f);
}

// ================== OLED 显示 ==================
void initOLED() {
  // TODO: 初始化 OLED
  // if (display.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR)) {
  //   oledPresent = true;
  //   display.clearDisplay();
  //   display.setTextSize(1);
  //   display.setTextColor(SSD1306_WHITE);
  //   display.println("Yelvti v3.0");
  //   display.display();
  // }
}

void updateOLED() {
  if (!oledPresent) return;
  // TODO: 显示多盆状态、WiFi、电量等
}

// ================== 舵机 / LED 补光灯 ==================
void initActuators() {
  // TODO: 初始化舵机
  // shadeServo.attach(PIN_SERVO);
  // shadeServo.write(0);

  // LED 补光灯 PWM
  ledcSetup(LED_LIGHT_PWM_CH, LED_LIGHT_PWM_FREQ, LED_LIGHT_PWM_RES);
  ledcAttachPin(PIN_LED_LIGHT, LED_LIGHT_PWM_CH);
  ledcWrite(LED_LIGHT_PWM_CH, 0);
}

void setShadeAngle(int angle) {
  shadeAngle = constrain(angle, 0, 180);
  // if (servoPresent) shadeServo.write(shadeAngle);
}

void setLight(bool on, int brightness = 255) {
  lightOn = on;
  lightBrightness = constrain(brightness, 0, 255);
  ledcWrite(LED_LIGHT_PWM_CH, lightOn ? lightBrightness : 0);
}

// ================== 水泵控制 ==================
void startPump(int potIndex, int durationSec) {
  if (potIndex < 0 || potIndex >= MAX_POTS) return;
  if (durationSec <= 0 || durationSec > PUMP_MAX_SECONDS) return;

  int pin = PIN_PUMP_1 + potIndex;
  digitalWrite(pin, HIGH);
  pots[potIndex].pumpRunning = true;
  pots[potIndex].pumpStartMs = millis();
  pots[potIndex].pumpDurationMs = durationSec * 1000;
}

void updatePumps() {
  for (int i = 0; i < MAX_POTS; i++) {
    if (!pots[i].pumpRunning) continue;
    int pin = PIN_PUMP_1 + i;
    if (millis() - pots[i].pumpStartMs >= (unsigned long)pots[i].pumpDurationMs) {
      digitalWrite(pin, LOW);
      pots[i].pumpRunning = false;
    }
  }
}

// ================== 联网与上传 ==================
bool connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return true;

  Serial.printf("[WiFi] 连接 %s ...\n", ssid);
  WiFi.begin(ssid, password);

  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < WIFI_TIMEOUT_MS) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("[WiFi] 已连接，IP: %s\n", WiFi.localIP().toString().c_str());
    return true;
  }
  Serial.println("[WiFi] 连接失败");
  return false;
}

float calcDryRate(PotData &pot) {
  // TODO: 基于历史记录计算干燥速率
  return 0.0f;
}

void uploadData() {
  if (!connectWiFi()) {
    currentLedState = LED_OFFLINE;
    return;
  }

  // 读取环境传感器
  readAHT20(currentTemp, currentHum);
  currentLight = readBH1750();
  waterLevelLow = readWaterLevel();
  batteryVoltage = readBatteryVoltage();
  batteryPercent = voltageToPercent(batteryVoltage);

  // 读取每盆土壤湿度
  for (int i = 0; i < MAX_POTS; i++) {
    pots[i].potId = i + 1;
    pots[i].soilMoisture = readSoilADC(PIN_SOIL_1 + i);
  }

  // 构建 JSON
  StaticJsonDocument<2048> doc;
  doc["device_id"] = deviceId;
  doc["run_mode"] = useDeepSleep ? "interval" : "continuous";
  doc["temperature"] = currentTemp;
  doc["humidity"] = currentHum;
  doc["light"] = currentLight;
  doc["water_level"] = !waterLevelLow;  // true = 正常
  doc["battery"] = batteryPercent;
  doc["battery_voltage"] = batteryVoltage;
  doc["led_status"] = currentLedState == LED_URGENT ? "red" :
                      currentLedState == LED_ADVICE ? "yellow" :
                      currentLedState == LED_WATERING ? "blue" : "green";

  JsonArray potsArr = doc.createNestedArray("pots");
  for (int i = 0; i < MAX_POTS; i++) {
    JsonObject p = potsArr.createNestedObject();
    p["pot_id"] = pots[i].potId;
    p["soil_moisture"] = pots[i].soilMoisture;
    p["dry_rate"] = calcDryRate(pots[i]);
    p["pump_executed"] = pots[i].pumpRunning;
  }

  String payload;
  serializeJson(doc, payload);
  Serial.printf("[HTTP] 上传: %s\n", payload.c_str());

  HTTPClient http;
  http.begin(serverUrl);
  http.addHeader("Content-Type", "application/json");
  int httpCode = http.POST(payload);

  if (httpCode == 200) {
    String resp = http.getString();
    Serial.printf("[HTTP] 响应: %s\n", resp.c_str());
    parseCommand(resp);
    currentLedState = LED_GOOD;
  } else {
    Serial.printf("[HTTP] 错误码: %d\n", httpCode);
    currentLedState = LED_OFFLINE;
  }
  http.end();
}

void parseCommand(const String &json) {
  StaticJsonDocument<1024> doc;
  DeserializationError err = deserializeJson(doc, json);
  if (err) {
    Serial.printf("[CMD] JSON 解析失败: %s\n", err.c_str());
    return;
  }

  JsonObject cmd = doc["command"];
  if (cmd.isNull()) return;

  // 浇水命令
  if (cmd["water"] | false) {
    int potId = cmd["pot_id"] | 1;
    int duration = cmd["pump_duration"] | 5;
    startPump(potId - 1, duration);
  }

  // 舵机遮光板
  if (cmd.containsKey("shade_angle")) {
    setShadeAngle(cmd["shade_angle"]);
  }

  // LED 补光灯
  if (cmd.containsKey("light_on")) {
    bool on = cmd["light_on"];
    int brightness = cmd["light_brightness"] | 255;
    setLight(on, brightness);
  }

  // 运行模式
  const char* mode = doc["run_mode"];
  if (mode) {
    useDeepSleep = (strcmp(mode, "interval") == 0);
    sleepIntervalUs = doc["sleep_interval_us"] | SLEEP_INTERVAL_US;
  }
}

// ================== 摄像头（规划中）=====================
bool captureAndUpload() {
  // TODO: 实现 OV2640 拍照并 base64 上传到 /api/capture
  Serial.println("[Camera] 摄像头功能待实现");
  return false;
}

// ================== Setup / Loop ==================
void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\n[Boot] 叶绿体 ESP32-P4 v3.0");

  // 初始化 GPIO
  for (int i = 0; i < MAX_POTS; i++) {
    pinMode(PIN_PUMP_1 + i, OUTPUT);
    digitalWrite(PIN_PUMP_1 + i, LOW);
    pinMode(PIN_SOIL_1 + i, INPUT);
  }
  pinMode(PIN_WATER_LEVEL, INPUT_PULLUP);
  pinMode(PIN_BATTERY, INPUT);

  // PWM 初始化
  ledcSetup(LED_PWM_CH_R, LED_PWM_FREQ, LED_PWM_RES);
  ledcSetup(LED_PWM_CH_G, LED_PWM_FREQ, LED_PWM_RES);
  ledcSetup(LED_PWM_CH_B, LED_PWM_FREQ, LED_PWM_RES);
  ledcAttachPin(PIN_LED_R, LED_PWM_CH_R);
  ledcAttachPin(PIN_LED_G, LED_PWM_CH_G);
  ledcAttachPin(PIN_LED_B, LED_PWM_CH_B);

  // I2C
  Wire.begin(PIN_I2C0_SDA, PIN_I2C0_SCL);

  // 可选外设
  initOLED();
  initActuators();

  setRGB(0x00FF00);
}

void loop() {
  updatePumps();
  updateStatusLED();
  updateOLED();

  unsigned long now = millis();
  if (now - lastUploadMs >= UPLOAD_INTERVAL_MS) {
    uploadData();
    lastUploadMs = now;
  }

  if (useDeepSleep) {
    // interval 模式：上传一次后进入 deep sleep
    Serial.printf("[Sleep] 进入 Deep Sleep，%llu us 后唤醒\n", sleepIntervalUs);
    ESP.deepSleep(sleepIntervalUs);
  }

  delay(100);
}
