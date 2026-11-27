import json
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal


ALLOWED_STATUSES = {"Applied", "Interview", "Rejected", "Offer"}

ALLOWED_FIELDS = {
    "company",
    "position",
    "status",
    "appliedDate",
    "jobUrl",
    "location",
    "notes",
}


def get_table():
    import boto3

    table_name = os.environ.get("JOBS_TABLE")

    if not table_name:
        raise RuntimeError("JOBS_TABLE environment variable is not configured")

    dynamodb = boto3.resource("dynamodb")
    return dynamodb.Table(table_name)


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "GET,POST,PUT,PATCH,DELETE,OPTIONS",
        },
        "body": json.dumps(body, default=json_serializer),
    }


def json_serializer(value):
    if isinstance(value, Decimal):
        return float(value)
    raise TypeError(f"Cannot serialize {type(value)}")


def get_request_details(event):
    method = (
        event.get("requestContext", {})
        .get("http", {})
        .get("method")
        or event.get("httpMethod", "GET")
    ).upper()

    path = event.get("rawPath") or event.get("path", "/jobs")
    path_id = event.get("pathParameters") or {}

    job_id = path_id.get("id")

    if not job_id:
        parts = path.strip("/").split("/")
        if len(parts) >= 2 and parts[0] == "jobs":
            job_id = parts[1]

    return method, job_id


def parse_body(event):
    body = event.get("body")

    if not body:
        return {}

    if event.get("isBase64Encoded"):
        import base64
        body = base64.b64decode(body).decode("utf-8")

    if isinstance(body, dict):
        return body

    return json.loads(body)


def handler(event, context):
    try:
        method, job_id = get_request_details(event)

        if method == "OPTIONS":
            return response(200, {"message": "CORS preflight successful"})

        table = get_table()

        # CREATE
        if method == "POST" and not job_id:
            data = parse_body(event)

            company = data.get("company")
            position = data.get("position")

            if not company or not position:
                return response(
                    400,
                    {"error": "Company and position are required"},
                )

            status = data.get("status", "Applied")

            if status not in ALLOWED_STATUSES:
                return response(
                    400,
                    {"error": "Invalid status"},
                )

            now = datetime.now(timezone.utc).isoformat()

            job = {
                "id": str(uuid.uuid4()),
                "company": company,
                "position": position,
                "status": status,
                "createdAt": now,
                "updatedAt": now,
            }

            for field in ALLOWED_FIELDS:
                if field in data and field not in {"company", "position", "status"}:
                    job[field] = data[field]

            table.put_item(Item=job)

            return response(201, job)

        # LIST ALL
        if method == "GET" and not job_id:
            result = table.scan()
            jobs = result.get("Items", [])

            while "LastEvaluatedKey" in result:
                result = table.scan(
                    ExclusiveStartKey=result["LastEvaluatedKey"]
                )
                jobs.extend(result.get("Items", []))

            jobs.sort(
                key=lambda item: item.get("createdAt", ""),
                reverse=True,
            )

            return response(200, {"jobs": jobs, "count": len(jobs)})

        # GET ONE
        if method == "GET" and job_id:
            result = table.get_item(Key={"id": job_id})
            job = result.get("Item")

            if not job:
                return response(404, {"error": "Job application not found"})

            return response(200, job)

        # UPDATE
        if method in {"PUT", "PATCH"} and job_id:
            data = parse_body(event)

            updates = {
                key: value
                for key, value in data.items()
                if key in ALLOWED_FIELDS
            }

            if not updates:
                return response(400, {"error": "No valid fields supplied"})

            if "status" in updates and updates["status"] not in ALLOWED_STATUSES:
                return response(400, {"error": "Invalid status"})

            existing = table.get_item(Key={"id": job_id}).get("Item")

            if not existing:
                return response(404, {"error": "Job application not found"})

            updates["updatedAt"] = datetime.now(timezone.utc).isoformat()

            expression_names = {}
            expression_values = {}
            update_parts = []

            for index, (key, value) in enumerate(updates.items()):
                name_key = f"#field{index}"
                value_key = f":value{index}"

                expression_names[name_key] = key
                expression_values[value_key] = value

                update_parts.append(f"{name_key} = {value_key}")

            result = table.update_item(
                Key={"id": job_id},
                UpdateExpression="SET " + ", ".join(update_parts),
                ExpressionAttributeNames=expression_names,
                ExpressionAttributeValues=expression_values,
                ReturnValues="ALL_NEW",
            )

            return response(200, result["Attributes"])

        # DELETE
        if method == "DELETE" and job_id:
            existing = table.get_item(Key={"id": job_id}).get("Item")

            if not existing:
                return response(404, {"error": "Job application not found"})

            table.delete_item(Key={"id": job_id})

            return response(200, {"message": "Job application deleted"})

        return response(404, {"error": "Route not found"})

    except json.JSONDecodeError:
        return response(400, {"error": "Invalid JSON request body"})

    except Exception:
        print("An unexpected error occurred while processing the request")
        return response(500, {"error": "Internal server error"})
