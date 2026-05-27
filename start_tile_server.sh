#!/bin/bash

# 瓦片服务器启动脚本
# 使用方法: ./start_tile_server.sh [选项]

# 设置脚本目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# 打印带颜色的消息
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# 显示帮助信息
show_help() {
    echo "瓦片服务器启动脚本"
    echo ""
    echo "使用方法:"
    echo "  $0 [选项]"
    echo ""
    echo "选项:"
    echo "  -h, --help              显示此帮助信息"
    echo "  -d, --tiles-dir DIR     指定瓦片目录 (默认: tiles)"
    echo "  -p, --port PORT         指定服务端口 (默认: 8080)"
    echo "  --host HOST             指定服务主机 (默认: 0.0.0.0)"
    echo "  --debug                 启用调试模式"
    echo "  --fallback MODE         瓦片缺失时的处理方式:"
    echo "                          - generate: 生成默认瓦片 (默认)"
    echo "                          - error: 返回404错误"
    echo "                          - transparent: 返回透明瓦片"
    echo "  --no-cors               禁用CORS支持"
    echo "  --enhanced              使用增强版服务器"
    echo ""
    echo "示例:"
    echo "  $0                                    # 使用默认配置启动"
    echo "  $0 -p 8081                           # 在8081端口启动"
    echo "  $0 -d /path/to/tiles --debug         # 指定瓦片目录并启用调试"
    echo "  $0 --enhanced --fallback transparent # 使用增强版，透明瓦片回退"
    echo ""
}

# 检查Python环境
check_python() {
    if ! command -v python3 &> /dev/null; then
        print_error "Python3 未安装"
        exit 1
    fi
    
    # 检查必要的Python包
    python3 -c "import flask, PIL" 2>/dev/null
    if [ $? -ne 0 ]; then
        print_warning "缺少必要的Python包，正在安装..."
        pip3 install flask pillow
        if [ $? -ne 0 ]; then
            print_error "安装Python包失败"
            exit 1
        fi
    fi
}

# 检查瓦片目录
check_tiles_directory() {
    local tiles_dir="$1"
    
    if [ ! -d "$tiles_dir" ]; then
        print_warning "瓦片目录 '$tiles_dir' 不存在，将自动创建"
        mkdir -p "$tiles_dir"
    else
        # 统计瓦片数量
        local tile_count=$(find "$tiles_dir" -name "*.png" 2>/dev/null | wc -l)
        if [ "$tile_count" -eq 0 ]; then
            print_warning "瓦片目录为空，服务器将生成默认瓦片"
        else
            print_success "找到 $tile_count 个瓦片文件"
        fi
    fi
}

# 默认参数
TILES_DIR="tiles"
PORT="8080"
HOST="0.0.0.0"
DEBUG=""
FALLBACK="generate"
NO_CORS=""
USE_ENHANCED=""

# 解析命令行参数
while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_help
            exit 0
            ;;
        -d|--tiles-dir)
            TILES_DIR="$2"
            shift 2
            ;;
        -p|--port)
            PORT="$2"
            shift 2
            ;;
        --host)
            HOST="$2"
            shift 2
            ;;
        --debug)
            DEBUG="--debug"
            shift
            ;;
        --fallback)
            FALLBACK="$2"
            shift 2
            ;;
        --no-cors)
            NO_CORS="--no-cors"
            shift
            ;;
        --enhanced)
            USE_ENHANCED="1"
            shift
            ;;
        *)
            print_error "未知选项: $1"
            show_help
            exit 1
            ;;
    esac
done

# 主程序
main() {
    print_info "瓦片服务器启动脚本"
    
    # 检查环境
    check_python
    check_tiles_directory "$TILES_DIR"
    
    # 选择服务器版本
    if [ "$USE_ENHANCED" = "1" ]; then
        SERVER_SCRIPT="tile_server_enhanced.py"
        print_info "使用增强版瓦片服务器"
    else
        SERVER_SCRIPT="tile_server.py"
        print_info "使用标准瓦片服务器"
    fi
    
    # 检查服务器脚本是否存在
    if [ ! -f "$SERVER_SCRIPT" ]; then
        print_error "服务器脚本 '$SERVER_SCRIPT' 不存在"
        exit 1
    fi
    
    # 构建启动命令
    if [ "$USE_ENHANCED" = "1" ]; then
        CMD="python3 $SERVER_SCRIPT --tiles-dir '$TILES_DIR' --port $PORT --host $HOST --fallback $FALLBACK $DEBUG $NO_CORS"
    else
        # 标准版本不支持命令行参数，直接启动
        CMD="python3 $SERVER_SCRIPT"
    fi
    
    print_info "启动命令: $CMD"
    print_info "按 Ctrl+C 停止服务器"
    echo ""
    
    # 启动服务器
    eval $CMD
}

# 运行主程序
main "$@"