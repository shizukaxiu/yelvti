/*
  植管 - BH1750FVI-TR 光照传感器独立测试
  =====================================
  用途：验证 BH1750 的 I2C 通信和光照读取是否正常
  接线：SDA → GPIO13, SCL → GPIO14（与主固件 config.h 一致）
  地址：0x23（ADDR接地）或 0x5C（ADDR接VCC）

  串口输出示例：
    [BH1750] 光照强度: 325.5 lux
*/

#include "../config.h"
#include <Wire.h>

// BH1750 命令
#define BH1750_POWER_ON    0x01
#define BH1750_CONT_HRES   0x10  // 连续高分辨率模式（1 lx精度）

uint8_t bh1750Addr = 0;

bool detectBH1750() {
  Wire1.beginTransmission(ADDR_BH1750);
  if (Wire1.endTransmission() == 0) {
    bh1750Addr = ADDR_BH1750;
    Serial.printf("[BH1750] ✅ 检测到设备 (0x%02X)\n", bh1750Addr);
    return true;
  }
  Wire1.beginTransmission(ADDR_BH1750_ALT);
  if (Wire1.endTransmission() == 0) {
    bh1750Addr = ADDR_BH1750_ALT;
    Serial.printf("[BH1750] ✅ 检测到设备 (0x%02X)\n", bh1750Addr);
    return true;
  }
  Serial.println("[BH1750] ⚠️ 未检测到设备 (0x23/0x5C)");
  return false;
}

void initBH1750() {
  if (bh1750Addr == 0) return;
  Wire1.beginTransmission(bh1750Addr);
  Wire1.write(BH1750_POWER_ON);
  Wire1.endTransmission();
  delay(10);
  Wire1.beginTransmission(bh1750Addr);
  Wire1.write(BH1750_CONT_HRES);
  Wire1.endTransmission();
  Serial.println("[BH1750] 已设置为连续高分辨率模式");
}

float readBH1750() {
  if (bh1750Addr == 0) return -1.0f;
  Wire1.requestFrom(bh1750Addr, (uint8_t)2);
  if (Wire1.available() < 2) return -1.0f;
  uint16_t raw = (Wire1.read() << 8) | Wire1.read();
  return raw / 1.2f;
}

void scanI2C() {
  Serial.println("\n[I2C] 扫描 BH1750 总线设备...");
  int nDevices = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire1.beginTransmission(addr);
    if (Wire1.endTransmission() == 0) {
      Serial.printf("[I2C] 发现设备: 0x%02X\n", addr);
      nDevices++;
    }
  }
  if (nDevices == 0) {
    Serial.println("[I2C] ⚠️ 未找到任何 I2C 设备！请检查接线。");
  } else {
    Serial.printf("[I2C] 共发现 %d 个设备\n", nDevices);
  }
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("====================================");
  Serial.println("  [植管] BH1750 光照传感器测试");
  Serial.println("  SDA=GPIO13, SCL=GPIO14, ADDR=0x23/0x5C");
  Serial.println("====================================");

  Wire1.begin(PIN_BH1750_SDA, PIN_BH1750_SCL);
  Serial.printf("[I2C] SDA=GPIO%d, SCL=GPIO%d\n", PIN_BH1750_SDA, PIN_BH1750_SCL);

  scanI2C();

  if (detectBH1750()) {
    initBH1750();
  }
}

void loop() {
  if (bh1750Addr != 0) {
    float lux = readBH1750();
    if (lux >= 0) {
      float rawLux = lux / LIGHT_CAL_FACTOR;
      Serial.printf("[BH1750] 原始: %.1f lux → 校正后: %.1f lux (factor=%.2f)\n",
                    rawLux, lux, LIGHT_CAL_FACTOR);
    } else {
      Serial.println("[BH1750] ❌ 读取失败");
    }
  } else {
    Serial.println("[BH1750] 设备未识别，跳过读取");
  }
  delay(1000);
}
