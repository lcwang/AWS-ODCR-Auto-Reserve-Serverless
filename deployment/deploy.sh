#!/bin/bash
# ODCR AWS托管服务部署脚本

set -e

# 配置变量
REGION=${AWS_REGION:-us-west-2}
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

echo "🚀 开始部署ODCR AWS托管服务..."
echo "📍 区域: $REGION"
echo "🏢 账户: $ACCOUNT_ID"

# 1. 创建IAM角色
echo "1️⃣ 创建IAM角色..."

# Lambda执行角色
aws iam create-role --role-name odcr-lambda-role --assume-role-policy-document '{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Service": "lambda.amazonaws.com"},
    "Action": "sts:AssumeRole"
  }]
}' || echo "Lambda角色已存在"

# 添加Lambda基本权限
aws iam attach-role-policy --role-name odcr-lambda-role \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole

# 添加EC2 ODCR权限
aws iam put-role-policy --role-name odcr-lambda-role --policy-name EC2ODCRPolicy --policy-document '{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": [
      "ec2:DescribeCapacityReservations",
      "ec2:ModifyCapacityReservation",
      "ec2:CreateCapacityReservation",
      "ec2:CreateTags"
    ],
    "Resource": "*"
  }]
}'

# Step Functions角色
aws iam create-role --role-name odcr-stepfunctions-role --assume-role-policy-document '{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Service": "states.amazonaws.com"},
    "Action": "sts:AssumeRole"
  }]
}' || echo "Step Functions角色已存在"

# 添加Lambda调用权限
aws iam put-role-policy --role-name odcr-stepfunctions-role --policy-name LambdaInvokePolicy --policy-document '{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Action": ["lambda:InvokeFunction"],
    "Resource": [
      "arn:aws:lambda:'$REGION':'$ACCOUNT_ID':function:create-odcr-lambda",
      "arn:aws:lambda:'$REGION':'$ACCOUNT_ID':function:odcr-manager-lambda"
    ]
  }]
}'

echo "✅ IAM角色创建完成"

# 2. 部署Lambda函数
echo "2️⃣ 部署Lambda函数..."

# 打包Lambda函数
cd ../lambda
zip create_odcr_lambda.zip create_odcr_lambda.py
zip odcr_manager_lambda.zip odcr_manager_lambda.py

# 创建Lambda函数
aws lambda create-function --function-name create-odcr-lambda \
  --runtime python3.9 --role arn:aws:iam::$ACCOUNT_ID:role/odcr-lambda-role \
  --handler create_odcr_lambda.lambda_handler \
  --zip-file fileb://create_odcr_lambda.zip --timeout 60 \
  --region $REGION || \
aws lambda update-function-code --function-name create-odcr-lambda \
  --zip-file fileb://create_odcr_lambda.zip --region $REGION

aws lambda create-function --function-name odcr-manager-lambda \
  --runtime python3.9 --role arn:aws:iam::$ACCOUNT_ID:role/odcr-lambda-role \
  --handler odcr_manager_lambda.lambda_handler \
  --zip-file fileb://odcr_manager_lambda.zip --timeout 60 \
  --region $REGION || \
aws lambda update-function-code --function-name odcr-manager-lambda \
  --zip-file fileb://odcr_manager_lambda.zip --region $REGION

# 清理临时文件
rm -f *.zip

echo "✅ Lambda函数部署完成"

# 3. 创建Step Function
echo "3️⃣ 创建Step Function..."

cd ../step-functions

# 替换模板中的区域和账户ID
sed "s/REGION/$REGION/g; s/ACCOUNT/$ACCOUNT_ID/g" state-machine.json > state-machine-deployed.json

# 创建状态机
aws stepfunctions create-state-machine --name "odcr-enhanced-manager" \
  --definition file://state-machine-deployed.json \
  --role-arn "arn:aws:iam::$ACCOUNT_ID:role/odcr-stepfunctions-role" \
  --region $REGION || \
aws stepfunctions update-state-machine \
  --state-machine-arn "arn:aws:states:$REGION:$ACCOUNT_ID:stateMachine:odcr-enhanced-manager" \
  --definition file://state-machine-deployed.json \
  --region $REGION

# 清理临时文件
rm -f state-machine-deployed.json

echo "✅ Step Function创建完成"

echo "🎉 部署完成！"
echo ""
echo "📋 使用方法:"
echo "# 创建新ODCR"
echo "aws stepfunctions start-execution \\"
echo "  --state-machine-arn \"arn:aws:states:$REGION:$ACCOUNT_ID:stateMachine:odcr-enhanced-manager\" \\"
echo "  --input '{\"create_new_odcr\": true, \"instance_type\": \"m5.large\", \"availability_zone\": \"us-west-2a\", \"instance_count\": 10}'"
echo ""
echo "# 增加现有ODCR容量"
echo "aws stepfunctions start-execution \\"
echo "  --state-machine-arn \"arn:aws:states:$REGION:$ACCOUNT_ID:stateMachine:odcr-enhanced-manager\" \\"
echo "  --input '{\"odcr_id\": \"cr-xxxxxxxxx\", \"increase_count\": 10}'"
