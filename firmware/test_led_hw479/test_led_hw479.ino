/*
  HW-479 RGB LED 测试程序
  =======================
  功能：依次点亮红、绿、蓝、黄、白，验证接线是否正确
  接线：
    HW-479 GND -> ESP32 GND
    HW-479 R   -> GPIO19
    HW-479 G   -> GPIO20
    HW-479 B   -> GPIO21
  上传后打开串口监视器（115200）观察输出
*/

#include "config.h"

// PWM 通道（与 config.h 保持一致）
#ifndef LED_PWM_CH_R
  #define LED_PWM_CH_R 0
  #define LED_PWM_CH_G 1
  #define LED_PWM_CH_B 2
  #define LED_PWM_FREQ 5000
  #define LED_PWM_RES  8
#endif

#ifndef PIN_LED_R
  #error "PIN_LED_R not defined. Please include the updated config.h"
#endif

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("[Test] HW-479 LED Test Starting...");

  // PWM 初始化
  ledcSetup(LED_PWM_CH_R, LED_PWM_FREQ, LED_PWM_RES);
  ledcAttachPin(PIN_LED_R, LED_PWM_CH_R);
  ledcSetup(LED_PWM_CH_G, LED_PWM_FREQ, LED_PWM_RES);
  ledcAttachPin(PIN_LED_G, LED_PWM_CH_G);
  ledcSetup(LED_PWM_CH_B, LED_PWM_FREQ, LED_PWM_RES);
  ledcAttachPin(PIN_LED_B, LED_PWM_CH_B);

  Serial.println("[Test] PWM initialized. R=GPIO" + String(PIN_LED_R) +
                 ", G=GPIO" + String(PIN_LED_G) + ", B=GPIO" + String(PIN_LED_B));
}

void setColor(uint8_t r, uint8_t g, uint8_t b) {
  ledcWrite(LED_PWM_CH_R, r);
  ledcWrite(LED_PWM_CH_G, g);
  ledcWrite(LED_PWM_CH_B, b);
}

void loop() {
  Serial.println("[Test] RED (R=255, G=0, B=0)");
  setColor(255, 0, 0);
  delay(1000);

  Serial.println("[Test] GREEN (R=0, G=255, B=0)");
  setColor(0, 255, 0);
  delay(1000);

  Serial.println("[Test] BLUE (R=0, G=0, B=255)");
  setColor(0, 0, 255);
  delay(1000);

  Serial.println("[Test] YELLOW (R=255, G=255, B=0)");
  setColor(255, 255, 0);
  delay(1000);

  Serial.println("[Test] WHITE (R=255, G=255, B=255)");
  setColor(255, 255, 255);
  delay(1000);

  Serial.println("[Test] OFF");
  setColor(0, 0, 0);
  delay(1000);
}
