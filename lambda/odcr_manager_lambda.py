import boto3
import json

def lambda_handler(event, context):
    ec2 = boto3.client('ec2')
    
    odcr_id = event.get('odcr_id')
    target_increase = event.get('increase_count', 1)
    
    # 拆分购买状态
    current_increased = event.get('current_increased', 0)
    current_attempt_size = event.get('current_attempt_size', target_increase)
    
    if not odcr_id:
        return {
            'statusCode': 400,
            'body': json.dumps('Missing odcr_id parameter')
        }
    
    remaining_increase = target_increase - current_increased
    
    # 如果已达到目标，返回完成状态
    if remaining_increase <= 0:
        return {
            'statusCode': 200,
            'body': json.dumps(f'Target achieved! Total increased: {current_increased} instances'),
            'completed': True
        }
    
    # 确定本次尝试增加的数量
    attempt_increase = min(current_attempt_size, remaining_increase)
    
    try:
        # 获取当前容量
        response = ec2.describe_capacity_reservations(
            CapacityReservationIds=[odcr_id]
        )
        
        current_capacity = response['CapacityReservations'][0]['TotalInstanceCount']
        new_capacity = current_capacity + attempt_increase
        
        # 尝试修改容量
        ec2.modify_capacity_reservation(
            CapacityReservationId=odcr_id,
            InstanceCount=new_capacity
        )
        
        new_increased = current_increased + attempt_increase
        
        # 如果还有剩余需要增加，继续拆分购买流程
        if new_increased < target_increase:
            return {
                'statusCode': 200,
                'body': json.dumps(f'Partial success: +{attempt_increase} instances. Progress: {new_increased}/{target_increase}'),
                'odcr_id': odcr_id,
                'increase_count': target_increase,
                'current_increased': new_increased,
                'current_attempt_size': target_increase - new_increased,
                'completed': False
            }
        else:
            return {
                'statusCode': 200,
                'body': json.dumps(f'Successfully increased capacity by {target_increase} instances'),
                'completed': True
            }
        
    except Exception as e:
        error_str = str(e)
        if 'InsufficientCapacity' in error_str or 'InsufficientInstanceCapacity' in error_str:
            # 容量不足，尝试减半
            new_attempt_size = max(1, current_attempt_size // 2)
            
            return {
                'statusCode': 200,
                'body': json.dumps(f'Insufficient capacity for +{attempt_increase}, trying +{new_attempt_size} next'),
                'odcr_id': odcr_id,
                'increase_count': target_increase,
                'current_increased': current_increased,
                'current_attempt_size': new_attempt_size,
                'completed': False
            }
        else:
            return {
                'statusCode': 500,
                'body': json.dumps(f'Error: {error_str}')
            }
