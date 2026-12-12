import os
import tempfile
import unittest

temp = tempfile.TemporaryDirectory()
os.environ["DATABASE"] = os.path.join(temp.name, "test.sqlite")
os.environ["SECRET_KEY"] = "test-only-secret"
from app import app, db, document_body

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()
        with app.app_context():
            db().execute("DELETE FROM docs")
            db().commit()

    def test_public_home(self):
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_admin_requires_login(self):
        self.assertEqual(self.client.get("/admin").status_code, 302)

    def test_formatting_escapes_html(self):
        rendered = str(document_body("## Heading\n**bold**\n<script>alert(1)</script>"))
        self.assertIn("<h2>Heading</h2>", rendered)
        self.assertIn("<strong>bold</strong>", rendered)
        self.assertNotIn("<script>", rendered)

    def test_draft_not_public(self):
        with app.app_context():
            db().execute("INSERT INTO docs(id,title,category,summary,body,status) VALUES(?,?,?,?,?,?)",
                         ("test", "Draft", "Инструкции", "", "private", "draft"))
            db().commit()
        self.assertEqual(self.client.get("/docs/test").status_code, 404)

    def test_csrf_required(self):
        self.assertEqual(self.client.post("/admin/login", data={}).status_code, 400)

if __name__ == "__main__":
    unittest.main()
