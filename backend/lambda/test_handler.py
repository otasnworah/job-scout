import json
import unittest
from unittest.mock import patch

import handler


class FakeTable:
    def __init__(self):
        self.items = {}

    def put_item(self, Item):
        self.items[Item["id"]] = Item

    def scan(self, **kwargs):
        return {"Items": list(self.items.values())}

    def get_item(self, Key):
        item = self.items.get(Key["id"])
        return {"Item": item} if item else {}

    def update_item(self, Key, **kwargs):
        item = self.items[Key["id"]]

        names = kwargs["ExpressionAttributeNames"]
        values = kwargs["ExpressionAttributeValues"]

        for name_key, value_key in zip(names, values):
            item[names[name_key]] = values[value_key]

        return {"Attributes": item}

    def delete_item(self, Key):
        self.items.pop(Key["id"], None)


class JobScoutTests(unittest.TestCase):

    def setUp(self):
        self.table = FakeTable()
        self.patch = patch("handler.get_table", return_value=self.table)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()

    def event(self, method, path="/jobs", body=None):
        return {
            "requestContext": {"http": {"method": method}},
            "rawPath": path,
            "body": json.dumps(body) if body is not None else None,
        }

    def create_job(self):
        result = handler.handler(
            self.event("POST", body={
                "company": "Amazon",
                "position": "Cloud Engineer",
            }),
            None,
        )
        return json.loads(result["body"])["id"]

    def test_create_job(self):
        result = handler.handler(
            self.event("POST", body={
                "company": "Amazon",
                "position": "Cloud Engineer",
            }),
            None,
        )
        self.assertEqual(result["statusCode"], 201)

    def test_create_requires_company_and_position(self):
        result = handler.handler(
            self.event("POST", body={"company": "Amazon"}),
            None,
        )
        self.assertEqual(result["statusCode"], 400)

    def test_list_jobs(self):
        self.create_job()
        result = handler.handler(self.event("GET"), None)
        self.assertEqual(json.loads(result["body"])["count"], 1)

    def test_get_missing_job(self):
        result = handler.handler(
            self.event("GET", "/jobs/missing"),
            None,
        )
        self.assertEqual(result["statusCode"], 404)

    def test_update_job_status(self):
        job_id = self.create_job()
        result = handler.handler(
            self.event("PATCH", f"/jobs/{job_id}", {"status": "Interview"}),
            None,
        )
        self.assertEqual(result["statusCode"], 200)
        self.assertEqual(json.loads(result["body"])["status"], "Interview")

    def test_update_missing_job(self):
        result = handler.handler(
            self.event("PATCH", "/jobs/missing", {"status": "Interview"}),
            None,
        )
        self.assertEqual(result["statusCode"], 404)

    def test_delete_job(self):
        job_id = self.create_job()
        result = handler.handler(
            self.event("DELETE", f"/jobs/{job_id}"),
            None,
        )
        self.assertEqual(result["statusCode"], 200)
        self.assertNotIn(job_id, self.table.items)

    def test_invalid_status(self):
        result = handler.handler(
            self.event("POST", body={
                "company": "Amazon",
                "position": "Engineer",
                "status": "Pending",
            }),
            None,
        )
        self.assertEqual(result["statusCode"], 400)


if __name__ == "__main__":
    unittest.main()
