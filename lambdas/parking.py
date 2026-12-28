"""Parking Management Lambda."""
import math
import base64
import hmac
import json
import logging
import os
import re
import secrets
import time
import urllib.parse

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)
_tables = {}


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def table(env):
    if env not in _tables:
        _tables[env] = boto3.resource("dynamodb").Table(os.environ[env])
    return _tables[env]


def scan(t):
    resp = t.scan()
    items = resp["Items"]
    while "LastEvaluatedKey" in resp:
        resp = t.scan(ExclusiveStartKey=resp["LastEvaluatedKey"])
        items.extend(resp["Items"])
    return items


def check_admin(event):
    supplied = (event.get("headers") or {}).get("x-admin-token", "")
    if not hmac.compare_digest(supplied.encode(), os.environ["ADMIN_TOKEN"].encode()):
        raise ApiError(401, "Invalid or missing admin token")


def json_body(event):
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode()
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        raise ApiError(400, "Body must be valid JSON")
    if not isinstance(data, dict):
        raise ApiError(400, "Body must be a JSON object")
    return data


def text(data, field, maximum=80):
    value = str(data.get(field, "")).strip()
    if not value or len(value) > maximum:
        raise ApiError(400, f"'{field}' is required (max {maximum} characters)")
    return value


def respond(status, body, content_type="application/json"):
    return {
        "statusCode": status,
        "headers": {"Content-Type": content_type, "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff"},
        "body": body if isinstance(body, str) else json.dumps(body),
    }

RATE = 50  # rupees per started hour


def fee(seconds):
    return max(1, math.ceil(seconds / 3600)) * RATE


def route(event, method, path):
    slots, tickets = table("SLOTS_TABLE_NAME"), table("TICKETS_TABLE_NAME")
    if method == "GET" and path == "/api/slots":
        return respond(200, {"slots": sorted(scan(slots), key=lambda s: s["id"])})
    check_admin(event)
    if method == "GET" and path == "/api/tickets":
        rows = [{**t, "since": int(t["since"]), "paid": int(t["paid"])} for t in scan(tickets)]
        return respond(200, {"tickets": sorted(rows, key=lambda t: -t["since"])})
    if method == "POST" and path == "/api/slots":
        slots.put_item(Item={"id": text(json_body(event), "slot", 10).upper(), "busy": False})
        return respond(200, {"saved": True})
    if method == "POST" and path == "/api/entries":
        data = json_body(event)
        slot = text(data, "slotId", 10)
        item = {"ticketId": secrets.token_hex(4).upper(), "slotId": slot,
                "plate": text(data, "plate", 15).upper(), "since": int(time.time()), "open": True, "paid": 0}
        try:
            slots.meta.client.transact_write_items(TransactItems=[
                {"Update": {"TableName": slots.name, "Key": {"id": slot}, "UpdateExpression": "SET busy = :yes",
                            "ConditionExpression": "busy = :no",
                            "ExpressionAttributeValues": {":yes": True, ":no": False}}},
                {"Put": {"TableName": tickets.name, "Item": item}}])
        except slots.meta.client.exceptions.TransactionCanceledException:
            raise ApiError(409, "Slot is occupied or does not exist")
        return respond(200, {"ticketId": item["ticketId"]})
    if method == "POST" and path == "/api/exits":
        ticket = tickets.get_item(Key={"ticketId": text(json_body(event), "ticketId", 20)}).get("Item")
        if not ticket or not ticket["open"]:
            raise ApiError(409, "No open ticket with that number")
        amount = fee(time.time() - int(ticket["since"]))
        try:
            slots.meta.client.transact_write_items(TransactItems=[
                {"Update": {"TableName": tickets.name, "Key": {"ticketId": ticket["ticketId"]},
                            "UpdateExpression": "SET #o = :no, paid = :p", "ConditionExpression": "#o = :yes",
                            "ExpressionAttributeNames": {"#o": "open"},
                            "ExpressionAttributeValues": {":no": False, ":yes": True, ":p": amount}}},
                {"Update": {"TableName": slots.name, "Key": {"id": ticket["slotId"]},
                            "UpdateExpression": "SET busy = :no", "ExpressionAttributeValues": {":no": False}}}])
        except slots.meta.client.exceptions.TransactionCanceledException:
            raise ApiError(409, "Ticket already closed")
        return respond(200, {"fee": amount})
    raise ApiError(404, "Not found")


def lambda_handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "/")
    logger.info("Request: %s %s", method, path)
    try:
        if method == "GET" and path == "/":
            with open(os.path.join(os.path.dirname(__file__), "dashboard.html"), encoding="utf-8") as f:
                return respond(200, f.read(), "text/html; charset=utf-8")
        if method == "GET" and path == "/api/session":
            check_admin(event)
            return respond(200, {"admin": True})
        return route(event, method, path)
    except ApiError as exc:
        return respond(exc.status, {"error": str(exc)})
