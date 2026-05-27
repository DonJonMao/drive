import sys
import os
import random
from datetime import datetime

# 添加项目根目录到 python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database import DatabaseManager

def delete_random_record():
    db_manager = DatabaseManager()
    
    # 获取连接
    connection = db_manager.get_connection()
    if connection is None:
        print("无法获取数据库连接")
        return

    try:
        with connection.cursor() as cursor:
            # 1. 查询当前所有ID
            cursor.execute("SELECT id, room_name FROM power_outage_events")
            rows = cursor.fetchall()
            
            if not rows:
                print("表中没有记录，无法删除。")
                return

            print(f"当前共有 {len(rows)} 条停电记录。")
            
            # 2. 随机选择一个ID
            target = random.choice(rows)
            target_id = target['id']
            target_name = target['room_name']
            
            print(f"选中删除的记录: ID={target_id}, 机房={target_name}")
            
            # 3. 执行删除
            delete_sql = "DELETE FROM power_outage_events WHERE id = %s"
            cursor.execute(delete_sql, (target_id,))
            connection.commit()
            
            if cursor.rowcount > 0:
                print(f"成功删除 ID={target_id} 的记录。")
            else:
                print("删除失败，未影响任何行。")
            
            # 4. 再次查询确认数量
            cursor.execute("SELECT COUNT(*) as count FROM power_outage_events")
            result = cursor.fetchone()
            new_count = result['count']
            print(f"删除后剩余记录数: {new_count}")

    except Exception as e:
        print(f"发生错误: {e}")
    finally:
        connection.close()

if __name__ == "__main__":
    delete_random_record()
