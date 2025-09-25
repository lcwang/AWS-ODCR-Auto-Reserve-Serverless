# ODCR AWS托管服务

Amazon EC2 On-Demand Capacity Reservation (ODCR) AWS托管自动化管理系统，基于Step Functions和Lambda，支持智能拆分购买。

## 🔗 相关项目
- **本地工具版本**: [ODCR-Local-Tool](https://github.com/lcwang/ODCR-Local-Tool) - 轻量级Python脚本，支持实时进度显示

## 🏗 架构

```
用户输入 → Step Function → Lambda函数 → EC2 ODCR API
                ↓
        自动重试和拆分购买逻辑
```

## 🚀 快速部署

### 1. 前置要求
- AWS CLI已配置
- 具有IAM、Lambda、Step Functions权限
- bash环境

### 2. 一键部署
```bash
cd deployment
./deploy.sh
```

### 3. 验证部署
```bash
aws stepfunctions list-state-machines --query 'stateMachines[?name==`odcr-enhanced-manager`]'
```

## 📋 使用方法

### 创建新ODCR
```bash
aws stepfunctions start-execution \
  --state-machine-arn "arn:aws:states:REGION:ACCOUNT:stateMachine:odcr-enhanced-manager" \
  --input '{
    "create_new_odcr": true,
    "instance_type": "m5.large",
    "availability_zone": "us-west-2a",
    "instance_count": 20,
    "capacity_reservation_preference": "open"
  }'
```

### 增加现有ODCR容量
```bash
aws stepfunctions start-execution \
  --state-machine-arn "arn:aws:states:REGION:ACCOUNT:stateMachine:odcr-enhanced-manager" \
  --input '{
    "odcr_id": "cr-xxxxxxxxx",
    "increase_count": 10
  }'
```

## 📊 监控

### Step Functions控制台
- 实时查看执行状态
- 查看重试进度
- 监控执行历史

### CloudWatch Logs
- Lambda函数详细日志
- 错误信息和调试信息

## 🔧 组件说明

### Lambda函数
- **create-odcr-lambda**: 创建新ODCR，支持拆分购买
- **odcr-manager-lambda**: 增加现有ODCR容量，支持拆分购买

### Step Functions
- **状态机**: 协调Lambda函数执行
- **重试逻辑**: 30秒间隔，最多1小时
- **错误处理**: 区分可重试和永久性错误

### IAM角色
- **odcr-lambda-role**: Lambda执行角色
- **odcr-stepfunctions-role**: Step Functions执行角色

## 🎯 特性

- ✅ **自动重试**: 容量不足时每30秒重试，最多1小时
- ✅ **拆分购买**: 自动降级重试 (20→10→5→2→1)
- ✅ **双模式**: 支持新建ODCR和增加现有容量
- ✅ **可视化监控**: Step Functions控制台实时状态
- ✅ **错误处理**: 区分可重试和永久性错误
- ✅ **云原生**: 无需本地环境，完全托管

## 🗑 清理资源

```bash
# 删除Step Function
aws stepfunctions delete-state-machine \
  --state-machine-arn "arn:aws:states:REGION:ACCOUNT:stateMachine:odcr-enhanced-manager"

# 删除Lambda函数
aws lambda delete-function --function-name create-odcr-lambda
aws lambda delete-function --function-name odcr-manager-lambda

# 删除IAM角色
aws iam delete-role-policy --role-name odcr-lambda-role --policy-name EC2ODCRPolicy
aws iam detach-role-policy --role-name odcr-lambda-role --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam delete-role --role-name odcr-lambda-role

aws iam delete-role-policy --role-name odcr-stepfunctions-role --policy-name LambdaInvokePolicy
aws iam delete-role --role-name odcr-stepfunctions-role
```
