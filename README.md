# Parking Management (AWS serverless)

CDK v2 / TypeScript infrastructure, Python 3.12 Lambda (`lambdas/parking.py`, UI in `lambdas/dashboard.html`).

Browser -> Lambda Function URL -> Lambda -> DynamoDB (2 tables)

## Routes

- Public: `GET /api/slots`
- Admin: `GET /api/tickets`, `POST /api/slots`, `POST /api/entries`, `POST /api/exits` and related delete routes

Admin routes need the header `x-admin-token`; the page sends it after you unlock Admin.

## Run, test, deploy

```bash
npm install
npm run build
npm test
npm run test:lambda
npx cdk bootstrap -c adminToken=<your-secret>   # first time only
npx cdk deploy parking-stack -c adminToken=<your-secret>
```

The token must be at least 12 characters. The deploy prints `AppUrl`.

## Notes

- Flat rate of Rs 50 per started hour (change `RATE`). Fees are collected by hand.
