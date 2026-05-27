#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import pymysql
import logging
from typing import List, Dict, Any, Tuple, Optional
import json
import math
from datetime import datetime

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DatabaseManager:
    """数据库管理器，使用PyMySQL连接MySQL"""
    
    def __init__(self, database: str = "cloud"):
        self.host = "localhost"
        self.user = "api_user"
        self.password = ""
        self.database = database
        self.connection = None
        
    def get_connection(self):
        """获取数据库连接"""
        try:
            # 每次请求都创建新的连接，避免多线程环境下的连接共享问题
            connection = pymysql.connect(
                host=self.host,
                user=self.user,
                password=self.password,
                database=self.database,
                charset='utf8mb4',
                cursorclass=pymysql.cursors.DictCursor
            )
            return connection
        except Exception as e:
            logger.error(f"数据库连接失败: {e}")
            return None
    
    def execute_query(self, sql: str) -> Tuple[bool, List[Dict[str, Any]]]:
        """执行SQL查询并返回结果
        
        Args:
            sql: SQL查询语句
            
        Returns:
            (success, data): 成功标志和查询结果
        """
        connection = None
        try:
            connection = self.get_connection()
            if connection is None:
                return False, []
                
            with connection.cursor() as cursor:
                cursor.execute(sql)
                result = cursor.fetchall()
                return True, result
        except Exception as e:
            logger.error(f"SQL查询失败: {e}")
            return False, []
        finally:
            if connection:
                try:
                    connection.close()
                except Exception as e:
                    logger.error(f"关闭连接失败: {e}")

    
    def get_machine_rooms_paginated(self, page: int = 1, page_size: int = 20, search: Optional[str] = None) -> Tuple[bool, List[Dict[str, Any]], int]:
        """分页获取机房信息
        
        Args:
            page: 页码（从1开始）
            page_size: 每页数量
            search: 搜索关键词（可选）
            
        Returns:
            (success, data, total): 成功标志、数据列表和总记录数
        """
        try:
            # 构建WHERE条件
            where_clause = ""
            if search:
                # 对搜索关键词进行转义
                search_escaped = search.replace("'", "\\'").replace('"', '\\"')
                where_clause = f"""WHERE room_name LIKE '%{search_escaped}%' 
                                 OR maintenance_unit LIKE '%{search_escaped}%' 
                                 OR room_level LIKE '%{search_escaped}%' 
                                 OR district LIKE '%{search_escaped}%' 
                                 OR city LIKE '%{search_escaped}%'"""
            
            # 首先获取总记录数
            count_sql = f"SELECT COUNT(*) as total FROM machine_room {where_clause}"
            success, count_result = self.execute_query(count_sql)
            
            if not success or not count_result:
                return False, [], 0
            
            total = int(count_result[0]['total'])
            
            # 计算OFFSET
            offset = (page - 1) * page_size
            
            # 获取分页数据
            data_sql = f"""
            SELECT id, room_name, maintenance_unit, room_level, district, city 
            FROM machine_room 
            {where_clause}
            ORDER BY id 
            LIMIT {page_size} OFFSET {offset}
            """
            
            success, data = self.execute_query(data_sql)
            
            if not success:
                return False, [], 0
            
            return True, data, total
            
        except Exception as e:
            logger.error(f"分页查询机房信息失败: {str(e)}")
            return False, [], 0
    
    def get_maintenance_units_paginated(self, page: int = 1, page_size: int = 10, search: str = None, unit_names: List[str] = None) -> Tuple[bool, List[Dict[str, Any]], int]:
        """
        分页获取维护单位信息
        
        Args:
            page: 页码（从1开始）
            page_size: 每页数量
            search: 搜索关键词（可选）
            unit_names: 指定的维护单位名称列表（可选）
            
        Returns:
            (是否成功, 维护单位列表, 总数量)
        """
        try:
            # 构建WHERE条件
            conditions = []
            params = []
            
            if search:
                # 模糊搜索
                conditions.append("(maintenance_unit LIKE %s OR district LIKE %s OR city LIKE %s)")
                params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
                
            if unit_names:
                # 精确匹配指定单位列表
                placeholders = ', '.join(['%s'] * len(unit_names))
                conditions.append(f"maintenance_unit IN ({placeholders})")
                params.extend(unit_names)
            
            where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
            
            # 获取总数量
            count_sql = f"""
                SELECT COUNT(DISTINCT maintenance_unit) as total
                FROM machine_room
                {where_clause}
            """
            
            # 使用参数化查询执行count
            success, count_result = self.execute_query_with_params(count_sql, tuple(params))
            if not success or not count_result:
                return False, [], 0
            
            total = count_result[0]['total']
            
            # 计算偏移量
            offset = (page - 1) * page_size
            
            # 获取分页数据
            data_sql = f"""
                SELECT 
                    maintenance_unit,
                    district,
                    city,
                    COUNT(*) as room_count
                FROM machine_room
                {where_clause}
                GROUP BY maintenance_unit, district, city
                ORDER BY maintenance_unit
                LIMIT %s OFFSET %s
            """
            
            # 添加分页参数
            query_params = params + [page_size, offset]
            
            success, data = self.execute_query_with_params(data_sql, tuple(query_params))
            if not success:
                return False, [], 0
            
            return True, data, total
            
        except Exception as e:
            logger.error(f"获取分页维护单位信息失败: {str(e)}")
            return False, [], 0
    
    def get_machine_rooms_by_unit(self, maintenance_unit: str, page: int = 1, page_size: int = 20) -> Tuple[bool, List[Dict[str, Any]], int]:
        """
        根据维护单位查询机房信息
        
        Args:
            maintenance_unit: 维护单位名称
            page: 页码（从1开始）
            page_size: 每页数量
            
        Returns:
            (是否成功, 机房列表, 总数量)
        """
        try:
            # 获取总数量
            count_sql = """
                SELECT COUNT(*) as total
                FROM machine_room
                WHERE maintenance_unit = %s
            """
            success, count_result = self.execute_query_with_params(count_sql, (maintenance_unit,))
            if not success or not count_result:
                return False, [], 0
            
            total = count_result[0]['total']
            
            # 如果没有找到任何机房，直接返回
            if total == 0:
                return True, [], 0
            
            # 计算偏移量
            offset = (page - 1) * page_size
            
            # 获取分页数据
            data_sql = """
                SELECT 
                    id,
                    room_name,
                    power,
                    backup_power_duration,
                    room_longitude,
                    room_latitude,
                    maintenance_unit,
                    station_name,
                    station_longitude,
                    station_latitude,
                    district,
                    city,
                    room_level
                FROM machine_room
                WHERE maintenance_unit = %s
                ORDER BY id
                LIMIT %s OFFSET %s
            """
            
            success, data = self.execute_query_with_params(data_sql, (maintenance_unit, page_size, offset))
            if not success:
                return False, [], 0
            
            return True, data, total
            
        except Exception as e:
            logger.error(f"根据维护单位查询机房信息失败: {str(e)}")
            return False, [], 0
    
    def execute_query_with_params(self, sql: str, params: tuple) -> Tuple[bool, List[Dict[str, Any]]]:
        """执行带参数的SQL查询并返回结果
        
        Args:
            sql: SQL查询语句
            params: 查询参数
            
        Returns:
            (success, data): 成功标志和查询结果
        """
        connection = None
        try:
            connection = self.get_connection()
            if connection is None:
                logger.error("无法获取数据库连接")
                return False, []
            
            with connection.cursor() as cursor:
                cursor.execute(sql, params)
                result = cursor.fetchall()
                logger.info(f"查询成功，返回 {len(result)} 条记录")
                return True, result
                
        except Exception as e:
            logger.error(f"执行查询失败: {str(e)}")
            return False, []
        finally:
            if connection:
                try:
                    connection.close()
                except Exception as e:
                    logger.error(f"关闭连接失败: {e}")

    
    def get_oil_generators_by_city_district(self, city: str, district: str) -> Tuple[bool, List[Dict[str, Any]]]:
        """根据city-district组合查询oil_generator表中的所有数据
        
        Args:
            city: 城市名称
            district: 区域名称
            
        Returns:
            (success, data): 成功标志和查询结果
        """
        try:
            # 构建查询SQL
            sql = """
                SELECT 
                    id,
                    generator_name,
                    generator_power,
                    district,
                    city
                FROM oil_generator
                WHERE city = %s AND district = %s
                ORDER BY id
            """
            city = city +"市"
            success, data = self.execute_query_with_params(sql, (city, district))
            
            if not success:
                logger.error(f"查询oil_generator表失败，city: {city}, district: {district}")
                return False, []
            
            logger.info(f"成功查询到 {len(data)} 条油机记录，city: {city}, district: {district}")
            return True, data
            
        except Exception as e:
            logger.error(f"根据city-district查询油机信息失败: {str(e)}")
            return False, []

    def test_connection(self) -> bool:
        """测试数据库连接"""
        connection = None
        try:
            connection = self.get_connection()
            if connection is None:
                logger.error("数据库连接测试失败")
                return False
                
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1 as test")
                result = cursor.fetchone()
                if result:
                    logger.info("数据库连接测试成功")
                    return True
                else:
                    logger.error("数据库连接测试失败")
                    return False
        except Exception as e:
            logger.error(f"数据库连接测试异常: {str(e)}")
            return False
        finally:
            if connection:
                try:
                    connection.close()
                except Exception as e:
                    logger.error(f"关闭连接失败: {e}")


    def get_power_outages_by_rooms_at_time(self, room_names: List[str], query_time: datetime) -> Tuple[bool, List[Dict[str, Any]]]:
        connection = None
        try:
            if not room_names:
                return True, []

            connection = self.get_connection()
            if connection is None:
                logger.error("无法获取数据库连接")
                return False, []

            placeholders = ",".join(["%s"] * len(room_names))
            sql = f"""
                SELECT 
                    room_name,
                    outage_start,
                    outage_end,
                    district,
                    city
                FROM power_outage_events
                WHERE room_name IN ({placeholders})
                  AND (outage_end > %s OR outage_end IS NULL)
            """

            params = tuple(room_names) + (query_time,)

            with connection.cursor() as cursor:
                cursor.execute(sql, params)
                result = cursor.fetchall()
                logger.info(f"停电查询返回 {len(result)} 条记录，查询时间: {query_time}")
                return True, result
        except Exception as e:
            logger.error(f"查询停电信息失败: {str(e)}")
            return False, []
        finally:
            if connection:
                try:
                    connection.close()
                except Exception as e:
                    logger.error(f"关闭连接失败: {e}")


    def get_current_power_outages(self, query_time: datetime) -> Tuple[bool, List[Dict[str, Any]]]:
        connection = None
        try:
            connection = self.get_connection()
            if connection is None:
                logger.error("无法获取数据库连接")
                return False, []

            sql = """
                SELECT 
                    id,
                    room_name,
                    outage_start,
                    outage_end,
                    district,
                    city,
                    unit
                FROM power_outage_events
                WHERE outage_start <= %s
                  AND outage_end   >= %s
                ORDER BY id
            """

            params = (query_time, query_time)

            with connection.cursor() as cursor:
                cursor.execute(sql, params)
                result = cursor.fetchall()
                logger.info(f"当前停电查询返回 {len(result)} 条记录，查询时间: {query_time}")
                return True, result
        except Exception as e:
            logger.error(f"查询当前停电信息失败: {str(e)}")
            return False, []
        finally:
            if connection:
                try:
                    connection.close()
                except Exception as e:
                    logger.error(f"关闭连接失败: {e}")


# 创建全局数据库管理器实例
db_manager = DatabaseManager()
