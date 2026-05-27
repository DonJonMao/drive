import paramiko
import os
import time
import schedule
import logging
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('/mnt/nvme/projects/drive/sftp_monitor.log'),
        logging.StreamHandler()
    ]
)

class SFTPMonitor:
    def __init__(self):
        self.hostname = '111.19.156.30'
        self.port = 39821
        # self.port = 22
        self.username = 'sftpuser1'
        self.password = 'K9$pQ3!zX7&rT2@wV'
        self.local_dir = '/mnt/nvme/projects/drive/data'
        self.remote_dir = '/'  # 默认根目录，根据实际需求调整
        
        # 确保本地目录存在
        if not os.path.exists(self.local_dir):
            os.makedirs(self.local_dir)

    def download_files(self):
        transport = None
        sftp = None
        try:
            logging.info("开始连接SFTP服务器...")
            transport = paramiko.Transport((self.hostname, self.port))
            transport.connect(username=self.username, password=self.password)
            sftp = paramiko.SFTPClient.from_transport(transport)
            
            logging.info(f"正在扫描远程目录: {self.remote_dir}")
            files = sftp.listdir_attr(self.remote_dir)
            
            for file_attr in files:
                # 忽略目录，只下载文件
                if file_attr.st_mode & 0o40000:  # 检查是否为目录
                    continue
                    
                remote_path = os.path.join(self.remote_dir, file_attr.filename)
                local_path = os.path.join(self.local_dir, file_attr.filename)
                
                # 检查文件是否需要下载（不存在或大小不同）
                should_download = True
                if os.path.exists(local_path):
                    local_size = os.path.getsize(local_path)
                    if local_size == file_attr.st_size:
                        should_download = False
                
                if should_download:
                    logging.info(f"正在下载: {file_attr.filename}")
                    sftp.get(remote_path, local_path)
                    logging.info(f"下载完成: {file_attr.filename}")
                
            logging.info("同步任务完成")
            
        except Exception as e:
            logging.error(f"发生错误: {str(e)}")
        finally:
            if sftp:
                sftp.close()
            if transport:
                transport.close()

def job():
    monitor = SFTPMonitor()
    monitor.download_files()

if __name__ == "__main__":
    logging.info("SFTP监控服务启动")
    
    # 立即执行一次
    job()
    
    # 每1小时执行一次，可以根据需要调整
    schedule.every(1).hours.do(job)
    
    while True:
        schedule.run_pending()
        time.sleep(1)
