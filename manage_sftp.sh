#!/bin/bash

BASE_DIR="/mnt/nvme/projects/drive"
SCRIPT_NAME="sftp_monitor.py"
SCRIPT_PATH="$BASE_DIR/$SCRIPT_NAME"
PID_FILE="$BASE_DIR/sftp_monitor.pid"
LOG_FILE="$BASE_DIR/sftp_monitor.log"

case "$1" in
    start)
        if [ -f "$PID_FILE" ]; then
            PID=$(cat "$PID_FILE")
            if ps -p "$PID" > /dev/null; then
                echo "服务正在运行 (PID: $PID)"
                exit 1
            else
                echo "PID文件存在但进程未运行，清理PID文件..."
                rm "$PID_FILE"
            fi
        fi
        
        echo "正在启动 SFTP 监控服务..."
        nohup python3 "$SCRIPT_PATH" >> "$LOG_FILE" 2>&1 &
        echo $! > "$PID_FILE"
        echo "服务已启动 (PID: $(cat $PID_FILE))"
        ;;
        
    stop)
        if [ -f "$PID_FILE" ]; then
            PID=$(cat "$PID_FILE")
            if ps -p "$PID" > /dev/null; then
                echo "正在停止服务 (PID: $PID)..."
                kill "$PID"
                rm "$PID_FILE"
                echo "服务已停止"
            else
                echo "进程未运行，清理PID文件"
                rm "$PID_FILE"
            fi
        else
            echo "服务未运行 (PID文件不存在)"
        fi
        ;;
        
    status)
        if [ -f "$PID_FILE" ]; then
            PID=$(cat "$PID_FILE")
            if ps -p "$PID" > /dev/null; then
                echo "状态: 运行中 (PID: $PID)"
                echo "--- 最近的日志 ---"
                tail -n 5 "$LOG_FILE"
            else
                echo "状态: 已停止 (异常退出)"
            fi
        else
            echo "状态: 已停止"
        fi
        ;;
        
    restart)
        $0 stop
        sleep 1
        $0 start
        ;;
        
    log)
        echo "正在查看日志 (按 Ctrl+C 退出)..."
        tail -f "$LOG_FILE"
        ;;
        
    *)
        echo "用法: $0 {start|stop|restart|status|log}"
        exit 1
        ;;
esac
exit 0
