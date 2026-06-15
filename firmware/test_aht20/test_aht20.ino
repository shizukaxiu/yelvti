/*
  植管 - AHT20 温度极简校准工具
  ==============================
  功能：连续显示温度，输入室温后自动算偏移
  接线：SDA→GPIO16, SCL→GPIO17, VCC→3.3V, GND→GND

  使用步骤：
    1. 烧录，打开串口监视器（115200，发送新行）
    2. 把传感器放在室内通风处，静置 3 分钟
    3. 看串口输出的温度，等读数稳定（波动<0.2）
    4. 输入 c → 按提示输入你的室温 → 自动算出偏移
    5. 抄下打印的 #define，贴到 config.h 里
*/

#include <Wire.h>

#define PIN_SDA   16
#define PIN_SCL   17
#define AHT_ADDR  0x38

// ========== AHT20 读取 ==========
bool readAHT(float &temp, float &hum) {
  Wire.beginTransmission(AHT_ADDR);
  Wire.write(0xAC); Wire.write(0x33); Wire.write(0x00);
  Wire.endTransmission();
  delay(80);

  uint8_t d[6];
  Wire.requestFrom(AHT_ADDR, (uint8_t)6);
  for (int i = 0; i < 6; i++) {
    if (Wire.available()) d[i] = Wire.read();
    else return false;
  }
  if (d[0] & 0x80) return false;

  uint32_t hRaw = ((uint32_t)d[1] << 12) | ((uint32_t)d[2] << 4) | (d[3] >> 4);
  uint32_t tRaw = ((uint32_t)(d[3] & 0x0F) << 16) | ((uint32_t)d[4] << 8) | d[5];
  hum  = (float)hRaw * 100.0f / 1048576.0f;
  temp = ((float)tRaw * 200.0f / 1048576.0f) - 50.0f;
  return true;
}

// 多次采样取平均温度
float sampleTemp(int n) {
  float sum = 0;
  int ok = 0;
  float h;
  for (int i = 0; i < n; i++) {
    float t;
    if (readAHT(t, h)) { sum += t; ok++; }
    delay(300);
  }
  return (ok > 0) ? sum / ok : 999;
}

// ========== 主程序 ==========
void setup() {
  Serial.begin(115200);
  delay(1000);

  Wire.begin(PIN_SDA, PIN_SCL);

  Serial.println(F("\n================================="));
  Serial.println(F("  AHT20 温度极简校准工具"));
  Serial.println(F("================================="));

  // 初始化 AHT20
  Wire.beginTransmission(AHT_ADDR);
  Wire.write(0xBE); Wire.write(0x08); Wire.write(0x00);
  Wire.endTransmission();
  delay(20);

  // 预热：先读几次把传感器唤醒
  float h;
  for (int i = 0; i < 3; i++) { float t; readAHT(t, h); delay(100); }

  Serial.println(F("传感器已就绪，正在连续读取..."));
  Serial.println(F("提示：把传感器放在室内通风处，等读数稳定后再校准\n"));
}

void loop() {
  // 每 2 秒读一次并显示
  float t, h;
  if (readAHT(t, h)) {
    Serial.printf("当前温度: %.2f °C    湿度: %.1f %%\n", t, h);
  } else {
    Serial.println(F("读取失败，检查接线"));
  }

  // 检查用户输入
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    cmd.toLowerCase();

    if (cmd == "c" || cmd == "cal") {
      // 进入校准流程
      Serial.println(F("\n--- 温度校准 ---"));
      Serial.println(F("正在采集... 请保持静止 3 秒"));
      float avg = sampleTemp(10);  // 10 次平均，约 3 秒

      if (avg > 900) {
        Serial.println(F("❌ 采集失败"));
        return;
      }
      Serial.printf("AHT20 测得: %.2f °C\n", avg);
      Serial.print(F("请输入你的室温（如 25.5）: "));

      // 等待用户输入参考温度
      while (!Serial.available()) delay(10);
      String input = Serial.readStringUntil('\n');
      input.trim();
      float room = input.toFloat();

      if (room == 0 && input != "0" && input != "0.0") {
        Serial.println(F("⚠️ 输入无效，已取消"));
        return;
      }

      float offset = room - avg;

      Serial.println(F("\n======== 校准结果 ========"));
      Serial.printf("你的室温    : %.2f °C\n", room);
      Serial.printf("传感器测得  : %.2f °C\n", avg);
      Serial.printf("温度偏移    : %.1f °C\n", offset);
      Serial.println(F("\n复制到 config.h:"));
      Serial.printf("#define TEMP_CAL_OFFSET  %.0f\n", round(offset));
      Serial.println(F("==========================\n"));
    }
    else if (cmd.length() > 0) {
      Serial.println(F("输入 c 开始校准，其他键忽略"));
    }
  }

  delay(2000);
}
