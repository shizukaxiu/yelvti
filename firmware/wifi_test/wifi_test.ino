/*
  极简 WiFi 测试程序
  ================
  只测试 WiFi 能否连接，不跑其他功能。
  
  结果判断：
  - 串口打印 "WiFi 连接成功！" → 网络正常
  - 串口打印 "WiFi 连接失败！" → 检查热点名称/密码/频段
*/

#include <WiFi.h>

// WiFi 配置（和主程序一样）
const char* ssid     = "HONOR 70";
const char* password = "shizuka111";

void setup() {
  Serial.begin(115200);
  delay(1000);
  
  Serial.println("\n========== WiFi 测试 ==========");
  Serial.print("连接热点: ");
  Serial.println(ssid);
  
  WiFi.begin(ssid, password);
  
  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 30) {
    delay(1000);
    Serial.print(".");
    attempts++;
  }
  Serial.println();
  
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("WiFi 连接成功！");
    Serial.print("ESP32 IP: ");
    Serial.println(WiFi.localIP());
    Serial.println("可以开始用主程序了！");
  } else {
    Serial.println("WiFi 连接失败！");
    Serial.print("错误码: ");
    Serial.println(WiFi.status());
    Serial.println("");
    Serial.println("排查建议:");
    Serial.println("1. 确认手机热点已开启");
    Serial.println("2. 确认热点名称和密码完全一致（大小写+空格）");
    Serial.println("3. 确认热点频段是 2.4GHz");
    Serial.println("4. 确认热点没有黑名单/设备数量限制");
    Serial.println("5. 尝试重启手机后重新开热点");
  }
}

void loop() {
  // 什么都不做，保持连接状态
  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("[心跳] WiFi 仍然在线，IP: " + WiFi.localIP().toString());
  } else {
    Serial.println("[心跳] WiFi 已断开！");
  }
  delay(5000);
}
