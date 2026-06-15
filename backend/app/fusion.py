"""
植管 - 多源传感器数据融合算法模块

融合土壤湿度、温度、空气湿度、光照强度和干燥速率，
计算综合植物水分需求指数 (PWDI) 和蒸散发参考速率 (ET₀)。
"""

import math
from typing import Dict, Optional


def calc_et0_hargreaves(temp_c: float, temp_max: float = None, temp_min: float = None,
                        solar_radiation_mj_m2_day: float = None, latitude: float = 30.0) -> float:
    """
    使用 Hargreaves 方程估算日参考蒸散发 ET₀ (mm/day)。
    适用于无风速和湿度数据的简化场景。

    公式: ET₀ = 0.0023 × (T_mean + 17.8) × (T_max - T_min)^0.5 × Ra
    其中 Ra 为大气顶层太阳辐射 (MJ/m²/day)。

    简化版（无日温差时退化为温度驱动估算）：
    ET₀ ≈ 0.0023 × (temp_c + 17.8) × √|solar_radiation| × 0.408
    """
    if solar_radiation_mj_m2_day is None:
        # 简化估算：根据温度和光照强度反推近似辐射
        # 光照 lux -> 粗略辐射 MJ/m²/day (室内光源，粗略近似)
        solar_radiation_mj_m2_day = 5.0  # 默认值

    if temp_max is not None and temp_min is not None:
        td = max(temp_max - temp_min, 0.1)
    else:
        # 无日温差，用经验系数 5°C 估算
        td = 5.0

    # 简化的 Ra 估算 (纬度30°附近，日均)
    ra = solar_radiation_mj_m2_day

    et0 = 0.0023 * (temp_c + 17.8) * math.sqrt(td) * ra
    return max(et0, 0.0)


def calc_vpd(temp_c: float, humidity_pct: float) -> float:
    """
    计算饱和水汽压差 VPD (kPa)。
    VPD 越大，植物蒸腾需求越强。

    公式:
    es = 0.6108 × exp(17.27 × T / (T + 237.3))  [饱和水汽压]
    ea = es × RH / 100                           [实际水汽压]
    VPD = es - ea
    """
    es = 0.6108 * math.exp((17.27 * temp_c) / (temp_c + 237.3))
    ea = es * (humidity_pct / 100.0)
    vpd = es - ea
    return max(vpd, 0.0)


def calc_pwdi(soil_moisture: float, temperature: float, humidity: float,
              light: float, dry_rate: float) -> Dict:
    """
    计算综合植物水分需求指数 (Plant Water Demand Index, PWDI)。
    范围 0-100，数值越高表示越需要浇水。

    融合逻辑：
    1. 土壤湿度 (权重 40%): 低于阈值直接高分，高于阈值低分
    2. 干燥趋势 (权重 25%): 干燥速率越快，分数越高
    3. 温度 (权重 15%): 温度越高蒸腾越强
    4. 光照 (权重 10%): 光照越强蒸腾越强
    5. 空气湿度 (权重 10%): 湿度越低蒸腾越强

    同时返回蒸散发速率 ET₀ 和水汽压差 VPD 作为参考指标。
    """

    # 1. 土壤湿度评分 (40%) — 反比例映射
    # sm < 20 -> 100分, sm > 80 -> 0分, 中间线性插值
    if soil_moisture <= 20:
        sm_score = 100.0
    elif soil_moisture >= 80:
        sm_score = 0.0
    else:
        sm_score = 100.0 * (80 - soil_moisture) / 60.0

    # 2. 干燥速率评分 (25%)
    # dry_rate > 8%/天 -> 100分, < 1%/天 -> 0分
    dry_score = min(max((dry_rate - 1.0) / 7.0 * 100.0, 0.0), 100.0)

    # 3. 温度评分 (15%) — 温度越高水分需求越大
    # temp > 35 -> 100, temp < 15 -> 0
    temp_score = min(max((temperature - 15.0) / 20.0 * 100.0, 0.0), 100.0)

    # 4. 光照评分 (10%)
    # light > 800 lux -> 100, < 100 lux -> 0
    light_score = min(max((light - 100.0) / 700.0 * 100.0, 0.0), 100.0)

    # 5. 空气湿度评分 (10%) — 湿度越低蒸腾越强
    # humidity < 30 -> 100, humidity > 80 -> 0
    hum_score = min(max((80.0 - humidity) / 50.0 * 100.0, 0.0), 100.0)

    # 综合加权
    pwdi = (
        sm_score * 0.40 +
        dry_score * 0.25 +
        temp_score * 0.15 +
        light_score * 0.10 +
        hum_score * 0.10
    )
    pwdi = max(0.0, min(100.0, pwdi))

    # 辅助指标
    vpd = calc_vpd(temperature, humidity)
    et0 = calc_et0_hargreaves(temperature)

    return {
        "pwdi": round(pwdi, 1),
        "sm_score": round(sm_score, 1),
        "dry_score": round(dry_score, 1),
        "temp_score": round(temp_score, 1),
        "light_score": round(light_score, 1),
        "hum_score": round(hum_score, 1),
        "vpd_kpa": round(vpd, 3),
        "et0_mm_day": round(et0, 2),
        "urgency_level": _urgency_level(pwdi)
    }


def _urgency_level(pwdi: float) -> str:
    """根据 PWDI 返回紧迫等级。"""
    if pwdi >= 70:
        return "urgent"      # 急需浇水
    elif pwdi >= 45:
        return "moderate"    # 建议浇水
    elif pwdi >= 25:
        return "watch"       # 注意观察
    else:
        return "good"        # 状态良好


def fuse_for_advice(soil_moisture: float, temperature: float, humidity: float,
                    light: float, dry_rate: float) -> Dict:
    """
    面向大模型建议的数据融合入口。
    返回融合后的所有指标，供 Prompt 使用。
    """
    fusion = calc_pwdi(soil_moisture, temperature, humidity, light, dry_rate)

    # 额外计算：预测多少天后会缺水（假设当前干燥速率持续）
    if dry_rate > 0.5 and soil_moisture > 20:
        days_to_dry = (soil_moisture - 20) / dry_rate
        fusion["days_to_dry"] = round(days_to_dry, 1)
    else:
        fusion["days_to_dry"] = None

    return fusion


def filter_outliers(values: list, window_size: int = 3) -> list:
    """
    滑动中值滤波，剔除传感器异常跳变值。
    适用于 ESP32 固件中的本地滤波。
    """
    if not values:
        return []
    result = []
    for i in range(len(values)):
        half = window_size // 2
        start = max(0, i - half)
        end = min(len(values), i + half + 1)
        window = sorted(values[start:end])
        result.append(window[len(window) // 2])
    return result
