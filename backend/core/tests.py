from django.test import TestCase



class ApiDocsTests(TestCase):
    """WP0: OpenAPI schema and Swagger UI are served."""

    def test_schema_is_served(self):
        response = self.client.get('/api/schema/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'NexGen QMS API', response.content)

    def test_docs_page_is_served(self):
        response = self.client.get('/api/docs/')
        self.assertEqual(response.status_code, 200)
