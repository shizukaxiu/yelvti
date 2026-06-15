/*
  植管 - SEN0193 电容式土壤湿度传感器 交互式精校工具 v2.0
  ========================================================
  功能：
    1. 引导式两点校准（空气 + 清水），自动采样取中位数
    2. 自动计算并打印建议的 SOIL_AIR_VALUE / SOIL_WATER_VALUE
    3. 校准后进入实时监测模式，可直接插回花盆观察
    4. 可选电池电压显示（提醒低电量时不要校准）

  接线：
    传感器信号线 → GPIO5
    传感器 VCC   → 3.3V（不要接 5V！）
    传感器 GND   → GND

  使用步骤：
    1. 烧录本程序，打开串口监视器（115200 baud）
    2. 输入 a 开始空气值采集（传感器暴露在空气中）
    3. 输入 w 开始水值采集（传感器插入清水）
    4. 抄下串口打印的 #define 值，贴到主固件 config.h 中
    5. 输入 m 进入监测模式，插回花盆验证读数

  注意：电容式传感器输出与湿度成反比
        空气中（最干）→ ADC 值最大
        水中（最湿）   → ADC 值最小
*/

// ========== 用户配置区（按需修改）==========
#define PIN_SOIL        5       // 土壤传感器 ADC 引脚
// #define PIN_BATTERY     35   // 电池分压 ADC 引脚（如未接分压电路请保持注释）

#define FILTER_WINDOW   10      // 滑动平均窗口（越大越稳，响应越慢）
#define SAMPLE_COUNT    20      // 每次校准采样次数
#define SAMPLE_INTERVAL_MS  500 // 采样间隔（毫秒）

// ========== 状态机定义 ==========
enum CalState {
  STATE_IDLE,           // 等待命令
  STATE_AIR_SAMPLING,   // 采集空气值（最干）
  STATE_WATER_SAMPLING, // 采集水值（最湿）
  STATE_DONE,           // 完成，显示结果
  STATE_MONITOR         // 实时监测模式
};

// ========== 全局变量 ==========
CalState state = STATE_IDLE;
int airSamples[SAMPLE_COUNT];
int waterSamples[SAMPLE_COUNT];
int airCount = 0;
int waterCount = 0;

float filterBuf[FILTER_WINDOW] = {0};
int filterIdx = 0;
bool filterReady = false;

// 校准结果（中位数，最可靠）
float airValue = 0;
float waterValue = 0;

// ========== 工具函数 ==========

/* 读取土壤 ADC，带滑动平均滤波 */
float readSoilADC() {
  int raw = analogRead(PIN_SOIL);

  filterBuf[filterIdx] = raw;
  filterIdx = (filterIdx + 1) % FILTER_WINDOW;
  if (filterIdx == 0) filterReady = true;

  float sum = 0;
  int count = filterReady ? FILTER_WINDOW : filterIdx;
  for (int i = 0; i < count; i++) sum += filterBuf[i];
  return sum / count;
}

/* 可选：读取电池电压（需外接 100K+100K 分压到 ADC） */
float readBatteryVoltage() {
#ifdef PIN_BATTERY
  int raw = analogRead(PIN_BATTERY);
  // 分压比 1:2，12bit ADC，3.3V 参考
  return raw * 3.3 / 4095.0 * 2.0;
#else
  return -1.0;
#endif
}

/* 计算中位数（抗偶发干扰比平均值好） */
float calculateMedian(int arr[], int n) {
  // 简单选择排序（n 很小，无需优化）
  for (int i = 0; i < n - 1; i++) {
    for (int j = i + 1; j < n; j++) {
      if (arr[i] > arr[j]) {
        int tmp = arr[i];
        arr[i] = arr[j];
        arr[j] = tmp;
      }
    }
  }
  if (n % 2 == 0) {
    return (arr[n / 2 - 1] + arr[n / 2]) / 2.0;
  }
  return arr[n / 2];
}

/* 打印命令帮助 */
void printHelp() {
  Serial.println(F("\n========== 命令列表 =========="));
  Serial.println(F("a / air     -> 开始采集【空气】中的 ADC（最干点）"));
  Serial.println(F("w / water   -> 开始采集【清水】中的 ADC（最湿点）"));
  Serial.println(F("m / monitor -> 进入实时监测模式（校准后可看花盆湿度）"));
  Serial.println(F("r / reset   -> 重置所有校准数据"));
  Serial.println(F("h / help    -> 显示此帮助"));
  Serial.println(F("=============================="));
}

/* 打印开机横幅 */
void printBanner() {
  Serial.println(F("\n========================================"));
  Serial.println(F("  [植管] SEN0193 交互式精校工具 v2.0"));
  Serial.println(F("========================================"));

  float bat = readBatteryVoltage();
  if (bat > 0) {
    Serial.printf("电池电压: %.2fV  ", bat);
    if (bat < 3.4) Serial.println(F("⚠️ 电量偏低，建议充电后校准"));
    else if (bat < 3.6) Serial.println(F("🟡 电量中等"));
    else Serial.println(F("🟢 电量充足"));
    Serial.println(F("提示：精校建议在 3.7~3.8V 常态电压下进行"));
  } else {
    Serial.println(F("电池监测未启用（如需监测，请取消 PIN_BATTERY 的注释）"));
  }
}

/* 重置校准数据 */
void resetCalibration() {
  state = STATE_IDLE;
  airCount = 0;
  waterCount = 0;
  airValue = 0;
  waterValue = 0;
  filterReady = false;
  filterIdx = 0;
  for (int i = 0; i < FILTER_WINDOW; i++) filterBuf[i] = 0;
  Serial.println(F("\n✓ 校准数据已重置"));
}

/* 开始空气采样 */
void startAirSampling() {
  state = STATE_AIR_SAMPLING;
  airCount = 0;
  filterReady = false;
  filterIdx = 0;
  for (int i = 0; i < FILTER_WINDOW; i++) filterBuf[i] = 0;

  Serial.println(F("\n>>> 【步骤 1/2】空气值采集"));
  Serial.println(F("    请将传感器探头完全暴露在空气中"));
  Serial.printf("    将自动采样 %d 次（约 %d 秒），请保持静止...\n",
                SAMPLE_COUNT, SAMPLE_COUNT * SAMPLE_INTERVAL_MS / 1000);
}

/* 开始水采样 */
void startWaterSampling() {
  if (airCount == 0) {
    Serial.println(F("\n⚠️ 请先采集空气值（输入 a）"));
    return;
  }
  state = STATE_WATER_SAMPLING;
  waterCount = 0;
  filterReady = false;
  filterIdx = 0;
  for (int i = 0; i < FILTER_WINDOW; i++) filterBuf[i] = 0;

  Serial.println(F("\n>>> 【步骤 2/2】水值采集"));
  Serial.println(F("    请将探头插入清水中（水面不要超过红色警戒线）"));
  Serial.printf("    将自动采样 %d 次（约 %d 秒），请保持静止...\n",
                SAMPLE_COUNT, SAMPLE_COUNT * SAMPLE_INTERVAL_MS / 1000);
}

/* 显示校准结果 */
void showResults() {
  state = STATE_DONE;
  airValue = calculateMedian(airSamples, airCount);
  waterValue = calculateMedian(waterSamples, waterCount);

  // 同时计算均值供参考
  float airMean = 0, waterMean = 0;
  for (int i = 0; i < airCount; i++) airMean += airSamples[i];
  for (int i = 0; i < waterCount; i++) waterMean += waterSamples[i];
  airMean /= airCount;
  waterMean /= waterCount;

  Serial.println(F("\n========================================"));
  Serial.println(F("           🎉 校准完成！"));
  Serial.println(F("========================================"));
  Serial.printf("空气值（最干）: 中位数=%.0f  均值=%.1f  样本=%d\n",
                airValue, airMean, airCount);
  Serial.printf("水值（最湿）  : 中位数=%.0f  均值=%.1f  样本=%d\n",
                waterValue, waterMean, waterCount);
  Serial.printf("ADC 量程      : %.0f\n", airValue - waterValue);

  Serial.println(F("\n-------- 复制到 config.h --------"));
  Serial.printf("#define SOIL_AIR_VALUE     %.0f   // 空气中实测（最干）\n", airValue);
  Serial.printf("#define SOIL_WATER_VALUE   %.0f   // 水中实测（最湿）\n", waterValue);
  Serial.println(F("----------------------------------"));

  // 合理性检查
  if (waterValue >= airValue) {
    Serial.println(F("\n❌ 错误：水值 ≥ 空气值！请检查："));
    Serial.println(F("    1. 传感器是否接反（信号线是否接了 GPIO5）"));
    Serial.println(F("    2. 传感器是否供电正常（应接 3.3V）"));
    Serial.println(F("    3. 传感器是否损坏"));
  } else if ((airValue - waterValue) < 300) {
    Serial.println(F("\n⚠️ 警告：ADC 量程过小（<300），读数可能不稳定。"));
    Serial.println(F("    建议检查：接线是否松动、线材是否过长"));
  } else if ((airValue - waterValue) > 2500) {
    Serial.println(F("\n⚠️ 警告：ADC 量程过大（>2500），可能有噪声干扰。"));
  } else {
    Serial.println(F("\n✓ 量程正常，校准结果可信。"));
  }

  Serial.println(F("\n输入 'm' 进入实时监测模式，插回花盆观察湿度变化"));
  Serial.println(F("输入 'r' 可重新开始校准"));
}

/* 串口命令处理 */
void handleSerial() {
  if (!Serial.available()) return;

  String cmd = Serial.readStringUntil('\n');
  cmd.trim();
  cmd.toLowerCase();

  if (cmd == "a" || cmd == "air") {
    startAirSampling();
  }
  else if (cmd == "w" || cmd == "water") {
    startWaterSampling();
  }
  else if (cmd == "m" || cmd == "monitor") {
    if (airCount == 0 || waterCount == 0) {
      Serial.println(F("\n⚠️ 请先完成校准（输入 a 和 w）"));
      return;
    }
    state = STATE_MONITOR;
    filterReady = false;
    filterIdx = 0;
    for (int i = 0; i < FILTER_WINDOW; i++) filterBuf[i] = 0;
    Serial.println(F("\n>>> 进入实时监测模式"));
    Serial.println(F("    将传感器插回花盆，观察湿度变化"));
    Serial.println(F("    输入任意命令返回菜单"));
  }
  else if (cmd == "r" || cmd == "reset") {
    resetCalibration();
    printHelp();
  }
  else if (cmd == "h" || cmd == "help") {
    printHelp();
  }
  else if (cmd.length() > 0) {
    Serial.println(F("未知命令，输入 h 查看帮助"));
  }
}

// ========== Arduino 生命周期 ==========

void setup() {
  Serial.begin(115200);
  delay(1000);

  pinMode(PIN_SOIL, INPUT);
  analogReadResolution(12);
  analogSetAttenuation(ADC_11db);

#ifdef PIN_BATTERY
  pinMode(PIN_BATTERY, INPUT);
#endif

  printBanner();
  printHelp();
}

void loop() {
  handleSerial();

  static unsigned long lastSample = 0;
  if (millis() - lastSample < SAMPLE_INTERVAL_MS) return;
  lastSample = millis();

  float adc = readSoilADC();

  switch (state) {

    case STATE_AIR_SAMPLING: {
      if (!filterReady) {
        Serial.printf("[Air] 预热中... 稳定后自动采样  ADC=%.0f\n", adc);
        return;
      }
      airSamples[airCount++] = (int)round(adc);
      Serial.printf("[Air] 采样 %02d/%d  ADC=%.0f\n", airCount, SAMPLE_COUNT, adc);

      if (airCount >= SAMPLE_COUNT) {
        Serial.println(F("\n✓ 空气采样完成！输入 'w' 开始水采样"));
        state = STATE_IDLE;
      }
      break;
    }

    case STATE_WATER_SAMPLING: {
      if (!filterReady) {
        Serial.printf("[Water] 预热中... 稳定后自动采样  ADC=%.0f\n", adc);
        return;
      }
      waterSamples[waterCount++] = (int)round(adc);
      Serial.printf("[Water] 采样 %02d/%d  ADC=%.0f\n", waterCount, SAMPLE_COUNT, adc);

      if (waterCount >= SAMPLE_COUNT) {
        showResults();
      }
      break;
    }

    case STATE_MONITOR: {
      float pct = 100.0f * (airValue - adc) / (airValue - waterValue);
      if (pct < 0.0f) pct = 0.0f;
      if (pct > 100.0f) pct = 100.0f;

      String status;
      if (pct < 20)       status = "🔴 极干";
      else if (pct < 40)  status = "🟠 偏干";
      else if (pct < 60)  status = "🟡 适中";
      else if (pct < 80)  status = "🟢 偏湿";
      else                status = "🔵 极湿";

      Serial.printf("[Monitor] ADC=%.0f  湿度=%.1f%%  %s\n", adc, pct, status.c_str());
      break;
    }

    default:
      // STATE_IDLE / STATE_DONE：静默，不刷屏
      break;
  }
}
