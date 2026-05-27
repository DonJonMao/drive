#!/bin/bash
# 数据库查询脚本
# 参数: $1 = SQL语句

if [ -z "$1" ]; then
    echo "Usage: $0 'SQL_STATEMENT'"
    exit 1
fi

# 使用配置文件执行MySQL查询
mysql --defaults-file=.my.cnf -D cloud -e "$1" 2>/dev/null