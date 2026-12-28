#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { ParkingStack } from '../lib/parking-stack';

const app = new cdk.App();

// Pass the secret at deploy time (-c adminToken=...) or set ADMIN_TOKEN. Never commit it.
new ParkingStack(app, 'parking-stack', {
  adminToken: app.node.tryGetContext('adminToken') ?? process.env.ADMIN_TOKEN ?? '',
  env: {
    account: process.env.CDK_DEFAULT_ACCOUNT,
    region: process.env.CDK_DEFAULT_REGION ?? 'us-east-1',
  },
});
