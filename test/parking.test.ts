import * as cdk from 'aws-cdk-lib';
import { Template } from 'aws-cdk-lib/assertions';
import { ParkingStack } from '../lib/parking-stack';

describe('ParkingStack', () => {
  const template = Template.fromStack(new ParkingStack(new cdk.App(), 'Test', { adminToken: 'test-token-123456' }));

  test('creates the Lambda, two tables and a public URL', () => {
    template.hasResourceProperties('AWS::Lambda::Function', { Runtime: 'python3.12', Handler: 'parking.lambda_handler' });
    template.resourceCountIs('AWS::DynamoDB::Table', 2);
    template.hasResourceProperties('AWS::Lambda::Url', { AuthType: 'NONE' });
  });

  test('rejects a short admin token', () => {
    expect(() => new ParkingStack(new cdk.App(), 'A', { adminToken: 'short' })).toThrow(/adminToken/);
  });
});
