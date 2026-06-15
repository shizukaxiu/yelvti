/*
  水泵 + LED + 传感器综合测试程序
  ================================
  功能：
    1. 初始化所有传感器（土壤湿度、AHT20温湿度、BH1750光照）
    2. LED初始状态：黄色（表示待机/就绪）
    3. 水泵每 30 秒循环一次：开启 10 秒，关闭 20 秒
    4. 水泵开启时 LED 变为蓝色
    5. 水泵关闭后 LED 变为绿色
  
  接线参考 config.h
*/

#include "config.h"
#include <Wire.h>

// 如果 config.h 没有定义，使用默认值
#ifndef PIN_PUMP
  #define PIN_PUMP 18
#endif
#ifndef PIN_LED_R
  #define PIN_LED_R 19
#endif
#ifndef PIN_LED_G
  #define PIN_LED_G 20
#endif
#ifndef PIN_LED_B
  #define PIN_LED_B 21
#endif

// 测试参数
#define PUMP_ON_TIME_MS   10000   // 水泵开启时长（毫秒）= 10秒
#define PUMP_OFF_TIME_MS  50000   // 水泵关闭时长（毫秒）= 50秒
#define CYCLE_PERIOD_MS   60000   // 总循环周期 = 60秒
#define INIT_WAIT_MS      50000   // 初始等待时间（毫秒）= 50秒

// LED 颜色定义（共阴极 PWM，255=最亮）
#define LED_OFF     0
#define LED_ON      255
#define LED_DIM     80

// 传感器状态
bool sensorAHT20OK = false;
bool sensorBH1750OK = false;

// 运行状态
enum State { STATE_INIT_WAIT, STATE_PUMP_ON, STATE_PUMP_OFF };
State currentState = STATE_INIT_WAIT;
unsigned long cycleStartTime = 0;
int cycleCount = 0;
bool firstCycleStarted = false;

// ========== LED 控制 ==========
void ledSetup() {
  // ESP32 Arduino Core v2.x LEDC API
  ledcSetup(LED_PWM_CH_R, LED_PWM_FREQ, LED_PWM_RES);
  ledcSetup(LED_PWM_CH_G, LED_PWM_FREQ, LED_PWM_RES);
  ledcSetup(LED_PWM_CH_B, LED_PWM_FREQ, LED_PWM_RES);
  ledcAttachPin(PIN_LED_R, LED_PWM_CH_R);
  ledcAttachPin(PIN_LED_G, LED_PWM_CH_G);
  ledcAttachPin(PIN_LED_B, LED_PWM_CH_B);
  Serial.println("[LED] RGB LED 已初始化");
}

void setLEDColor(uint8_t r, uint8_t g, uint8_t b) {
  ledcWrite(LED_PWM_CH_R, r);
  ledcWrite(LED_PWM_CH_G, g);
  ledcWrite(LED_PWM_CH_B, b);
}

void setLEDYellow() { setLEDColor(LED_ON, LED_ON, LED_OFF); }
void setLEDGreen() { setLEDColor(LED_OFF, LED_ON, LED_OFF); }
void setLEDBlue()  { setLEDColor(LED_OFF, LED_OFF, LED_ON); }
void setLEDRed()   { setLEDColor(LED_ON, LED_OFF, LED_OFF); }
void setLEDOff()   { setLEDColor(LED_OFF, LED_OFF, LED_OFF); }

// ========== 传感器初始化 ==========
bool initAHT20() {
  Wire1.begin(PIN_AHT20_SDA, PIN_AHT20_SCL);
  Wire1.beginTransmission(ADDR_AHT20);
  uint8_t err = Wire1.endTransmission();
  if (err == 0) {
    Wire1.beginTransmission(ADDR_AHT20);
    Wire1.write(0xBE);
    Wire1.write(0x08);
    Wire1.write(0x00);
    Wire1.endTransmission();
    delay(10);
    Serial.println("[Sensor] AHT20 温湿度传感器已连接");
    return true;
  }
  Serial.println("[Sensor] AHT20 未检测到！");
  return false;
}

bool initBH1750() {
  Wire.begin(PIN_BH1750_SDA, PIN_BH1750_SCL);
  Wire.beginTransmission(ADDR_BH1750);
  uint8_t err = Wire.endTransmission();
  if (err == 0) {
    Wire.beginTransmission(ADDR_BH1750);
    Wire.write(0x10);
    Wire.endTransmission();
    delay(180);
    Serial.println("[Sensor] BH1750 光照传感器已连接");
    return true;
  }
  Wire.beginTransmission(ADDR_BH1750_ALT);
  err = Wire.endTransmission();
  if (err == 0) {
    Wire.beginTransmission(ADDR_BH1750_ALT);
    Wire.write(0x10);
    Wire.endTransmission();
    delay(180);
    Serial.println("[Sensor] BH1750 光照传感器已连接（备用地址）");
    return true;
  }
  Serial.println("[Sensor] BH1750 未检测到！");
  return false;
}

void initSoilSensor() {
  pinMode(PIN_SOIL, INPUT);
  Serial.println("[Sensor] 土壤湿度传感器（电容式）已初始化");
}

// ========== 主程序 ==========
void setup() {
  Serial.begin(115200);
  delay(1000);

  Serial.println("\n====================================");
  Serial.println("  [Test] 水泵 + LED + 传感器测试");
  Serial.println("====================================");

  // 初始化 LED
  ledSetup();
  setLEDYellow();
  Serial.println("[Test] LED 初始状态：黄色（待机）");

  // 初始化水泵
  pinMode(PIN_PUMP, OUTPUT);
  digitalWrite(PIN_PUMP, LOW);
  Serial.print("[Test] 水泵控制引脚: GPIO");
  Serial.println(PIN_PUMP);

  // 初始化传感器
  Serial.println("\n[Test] ----- 初始化传感器 -----");
  initSoilSensor();
  sensorAHT20OK = initAHT20();
  sensorBH1750OK = initBH1750();
  
  Serial.print("[Test] 传感器状态: 土壤=OK");
  Serial.print(", AHT20="); Serial.print(sensorAHT20OK ? "OK" : "FAIL");
  Serial.print(", BH1750="); Serial.println(sensorBH1750OK ? "OK" : "FAIL");
  
  Serial.println("\n[Test] 测试参数:");
  Serial.print("  开启时长: "); Serial.print(PUMP_ON_TIME_MS / 1000); Serial.println(" 秒");
  Serial.print("  关闭时长: "); Serial.print(PUMP_OFF_TIME_MS / 1000); Serial.println(" 秒");
  Serial.print("  循环周期: "); Serial.print(CYCLE_PERIOD_MS / 1000); Serial.println(" 秒");
  Serial.println("====================================\n");

  // 进入初始等待阶段（LED黄色，传感器全亮，等待50秒）
  cycleStartTime = millis();
  currentState = STATE_INIT_WAIT;
  setLEDYellow();
  Serial.println("[Test] 进入初始等待阶段：LED黄色，传感器全亮，等待 50 秒...");
}

void loop() {
  unsigned long elapsed = millis() - cycleStartTime;

  if (currentState == STATE_INIT_WAIT) {
    // 初始等待阶段（0 ~ 50秒）：LED黄色，水泵关闭
    if (elapsed >= INIT_WAIT_MS) {
      // 等待结束，开始第一个周期
      currentState = STATE_PUMP_ON;
      cycleStartTime = millis();  // 重置计时器为周期起点
      digitalWrite(PIN_PUMP, HIGH);
      setLEDBlue();
      cycleCount = 1;
      Serial.println("[Test] >>> 第 1 周期开始 | 水泵开启 | LED: 蓝色");
    }
  }
  else if (currentState == STATE_PUMP_ON) {
    // 水泵开启阶段（0 ~ 10秒）
    if (elapsed >= PUMP_ON_TIME_MS) {
      // 切换到关闭阶段
      currentState = STATE_PUMP_OFF;
      digitalWrite(PIN_PUMP, LOW);
      setLEDGreen();
      Serial.println("[Test] <<< 水泵关闭 | LED: 绿色");
    }
  }
  else if (currentState == STATE_PUMP_OFF) {
    // 水泵关闭阶段（10 ~ 60秒）
    if (elapsed >= CYCLE_PERIOD_MS) {
      // 新周期开始
      cycleCount++;
      cycleStartTime = millis();
      currentState = STATE_PUMP_ON;
      digitalWrite(PIN_PUMP, HIGH);
      setLEDBlue();
      Serial.print("[Test] >>> 第 ");
      Serial.print(cycleCount);
      Serial.println(" 周期开始 | 水泵开启 | LED: 蓝色");
    }
  }

  delay(50);  // 小延迟降低 CPU 占用
}
