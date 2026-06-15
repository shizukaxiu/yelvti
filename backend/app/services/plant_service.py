"""
叶绿体 · 植物服务

提供植物数据库查询、分类、搜索等功能。
"""

from typing import Dict, List, Optional

from app.data.plants import PLANT_BY_NAME, PLANT_DATABASE


def get_all_plants() -> List[Dict]:
    """返回全部植物列表。"""
    return PLANT_DATABASE


def get_plant_by_name(name: str) -> Optional[Dict]:
    """根据名称获取植物详情。"""
    return PLANT_BY_NAME.get(name)


def search_plants(keyword: str) -> List[Dict]:
    """根据关键词模糊搜索植物名称。"""
    keyword = keyword.strip().lower()
    if not keyword:
        return PLANT_DATABASE
    return [p for p in PLANT_DATABASE if keyword in p["name"].lower()]


def get_categories() -> List[str]:
    """返回所有植物分类。"""
    from app.data.plants import PLANT_CATEGORIES

    return PLANT_CATEGORIES


def get_plants_by_category(category: str) -> List[Dict]:
    """根据分类筛选植物。"""
    return [p for p in PLANT_DATABASE if p["category"] == category]
