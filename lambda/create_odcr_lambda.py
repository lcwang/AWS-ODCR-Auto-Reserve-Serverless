import boto3
import json
from datetime import datetime

def lambda_handler(event, context):
    ec2 = boto3.client('ec2')
    
    instance_type = event.get('instance_type')
    availability_zone = event.get('availability_zone')
    target_count = event.get('instance_count', 1)
    capacity_preference = event.get('capacity_reservation_preference', 'open')
    
    # 拆分购买状态
    current_purchased = event.get('current_purchased', 0)
    current_attempt_size = event.get('current_attempt_size', target_count)
    created_odcrs = event.get('created_odcrs', [])
    
    if not instance_type or not availability_zone:
        return {
            'statusCode': 400,
            'body': json.dumps('Missing required parameters')
        }
    
    remaining_count = target_count - current_purchased
    
    # 如果已达到目标，返回完成状态
    if remaining_count <= 0:
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': f'Target achieved! Created {len(created_odcrs)} ODCRs with total {current_purchased} instances',
                'created_odcrs': created_odcrs,
                'total_purchased': current_purchased
            }),
            'completed': True
        }
    
    # 确定本次尝试购买的数量
    attempt_count = min(current_attempt_size, remaining_count)
    
    timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
    instance_type_clean = instance_type.replace('.', '')
    az_clean = availability_zone.replace('-', '')
    
    try:
        response = ec2.create_capacity_reservation(
            InstanceType=instance_type,
            InstancePlatform='Linux/UNIX',
            AvailabilityZone=availability_zone,
            InstanceCount=attempt_count,
            EbsOptimized=True,
            Tenancy='default',
            EndDateType='unlimited',
            InstanceMatchCriteria=capacity_preference
        )
        
        odcr_id = response['CapacityReservation']['CapacityReservationId']
        new_purchased = current_purchased + attempt_count
        created_odcrs.append({
            'odcr_id': odcr_id,
            'instance_count': attempt_count
        })
        
        # 如果还有剩余需要购买，继续拆分购买流程
        if new_purchased < target_count:
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': f'Partial success: {attempt_count} instances. Progress: {new_purchased}/{target_count}',
                    'created_odcrs': created_odcrs
                }),
                'instance_type': instance_type,
                'availability_zone': availability_zone,
                'instance_count': target_count,
                'current_purchased': new_purchased,
                'current_attempt_size': target_count - new_purchased,
                'capacity_reservation_preference': capacity_preference,
                'created_odcrs': created_odcrs,
                'completed': False
            }
        else:
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': f'Successfully created ODCR with {target_count} instances',
                    'created_odcrs': created_odcrs
                }),
                'completed': True
            }
        
    except Exception as e:
        error_str = str(e)
        if 'InsufficientCapacity' in error_str or 'InsufficientInstanceCapacity' in error_str:
            # 容量不足，尝试减半
            new_attempt_size = max(1, current_attempt_size // 2)
            
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': f'Insufficient capacity for {attempt_count}, trying {new_attempt_size} next',
                    'created_odcrs': created_odcrs
                }),
                'instance_type': instance_type,
                'availability_zone': availability_zone,
                'instance_count': target_count,
                'current_purchased': current_purchased,
                'current_attempt_size': new_attempt_size,
                'capacity_reservation_preference': capacity_preference,
                'created_odcrs': created_odcrs,
                'completed': False
            }
        else:
            return {
                'statusCode': 500,
                'body': json.dumps(f'Error: {error_str}')
            }
