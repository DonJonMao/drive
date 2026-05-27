import os
import stat
import io
import csv
import logging
# import time
# import schedule
import paramiko
import pymysql

# 屏蔽 paramiko 的 INFO 日志
logging.getLogger("paramiko").setLevel(logging.WARNING)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/home/sn_maozhifang/projects/drive/sftp_ingest_outages.log'),
        logging.StreamHandler()
    ]
)

HOST = '111.19.156.30'
PORT = 39821
USER = 'sftpuser1'
PASSWORD = 'K9$pQ3!zX7&rT2@wV'
REMOTE_DIR = '/upload'

DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_USER = os.getenv('DB_USER', 'api_user')
DB_PASS = os.getenv('DB_PASS', 'wangguan123')
DB_NAME = os.getenv('DB_NAME', 'cloud')
DB_CFG = dict(host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME, charset='utf8mb4', cursorclass=pymysql.cursors.DictCursor)

def connect_db():
    logging.info(f"Connecting to DB: {DB_HOST}/{DB_NAME}")
    return pymysql.connect(**DB_CFG)

def record_exists(conn, room_name, outage_start, outage_end):
    with conn.cursor() as cur:
        cur.execute(
            'SELECT COUNT(*) AS cnt FROM power_outage_events WHERE room_name=%s AND outage_start=%s AND outage_end=%s',
            (room_name, outage_start, outage_end)
        )
        r = cur.fetchone()
        return r['cnt'] > 0

def find_room_meta(conn, room_name):
    with conn.cursor() as cur:
        cur.execute(
            'SELECT district, city, maintenance_unit FROM machine_room WHERE room_name=%s LIMIT 1',
            (room_name,)
        )
        r = cur.fetchone()
        return r

def insert_outage(conn, room_name, outage_start, outage_end, district, city, unit):
    logging.info(f"插入数据: room={room_name}, time={outage_start}~{outage_end}, area={district}/{city}")
    with conn.cursor() as cur:
        cur.execute(
            'INSERT INTO power_outage_events (room_name, outage_start, outage_end, district, city, unit) VALUES (%s,%s,%s,%s,%s,%s)',
            (room_name, outage_start, outage_end, district, city, unit)
        )
    conn.commit()

def process_csv_stream(conn, fp):
    reader = csv.DictReader(fp)
    for row in reader:
        room_name = (row.get('room_name') or '').strip()
        outage_start = (row.get('outage_start') or '').strip()
        outage_end = (row.get('outage_end') or '').strip()
        if not room_name or not outage_start or not outage_end:
            logging.warning(f"跳过无效行: {row}")
            continue
        if record_exists(conn, room_name, outage_start, outage_end):
            # logging.info(f"跳过重复记录: {room_name} {outage_start}")
            continue
        meta = find_room_meta(conn, room_name)
        if not meta:
            logging.warning(f"未找到机房元数据: {room_name}, 跳过")
            continue
        insert_outage(conn, room_name, outage_start, outage_end, meta['district'], meta['city'], meta['maintenance_unit'])

def main():
    transport = None
    sftp = None
    conn = None
    processed = []
    try:
        conn = connect_db()
        logging.info(f"Connecting to SFTP: {HOST}:{PORT}")
        transport = paramiko.Transport((HOST, PORT))
        transport.connect(username=USER, password=PASSWORD)
        sftp = paramiko.SFTPClient.from_transport(transport)
        logging.info(f"SFTP Connected. Listing {REMOTE_DIR}")
        
        entries = sftp.listdir_attr(REMOTE_DIR)
        for e in entries:
            if stat.S_ISDIR(e.st_mode):
                continue
            remote_path = os.path.join(REMOTE_DIR, e.filename)
            try:
                if not e.filename.lower().endswith('.csv'):
                    continue
                
                logging.info(f"开始处理文件: {remote_path}")
                f = sftp.open(remote_path, 'r')
                with io.TextIOWrapper(f, encoding='utf-8-sig') as tfp:
                    process_csv_stream(conn, tfp)
                processed.append(remote_path)
                logging.info(f"文件处理完成: {remote_path}")
            except Exception as ex:
                logging.error(f'处理文件失败 {remote_path}: {ex}')
        
        for remote_path in processed:
            try:
                logging.info(f"删除远程文件: {remote_path}")
                sftp.remove(remote_path)
            except Exception as ex:
                logging.error(f'删除文件失败 {remote_path}: {ex}')
                
    except Exception as e:
        logging.error(f'运行失败: {e}')
    finally:
        try:
            if conn:
                conn.close()
        except Exception:
            pass
        try:
            if sftp:
                sftp.close()
        except Exception:
            pass
        try:
            if transport:
                transport.close()
        except Exception:
            pass

if __name__ == '__main__':
    main()


# nohup python3 /mnt/nvme/projects/drive/sftp_ingest_outages.py >> /mnt/nvme/projects/drive/sftp_ingest_outages.log 2>&1 &
