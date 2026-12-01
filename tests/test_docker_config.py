"""
AI-OS Doctor - Docker Containerization & Deployment Configuration Test Suite
Verifies Dockerfile directives, multi-container orchestration integrity in docker-compose.yml,
Nginx reverse proxy routing syntax, and environment definitions.
"""

import sys
import unittest
from pathlib import Path
import yaml

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class TestDockerConfiguration(unittest.TestCase):
    """Validation test suite for container manifests and deployment infrastructure."""

    def test_dockerfile_structure_and_security(self):
        """Verifies backend/Dockerfile adheres to container security and packaging standards."""
        dockerfile_path = PROJECT_ROOT / "backend" / "Dockerfile"
        self.assertTrue(dockerfile_path.is_file(), "backend/Dockerfile must exist.")

        content = dockerfile_path.read_text(encoding="utf-8")
        self.assertIn("FROM python:3.12-slim", content)
        self.assertIn("WORKDIR /app", content)
        self.assertIn("EXPOSE 8000", content)
        self.assertIn("HEALTHCHECK", content)
        self.assertIn("useradd", content, "Dockerfile must configure non-root user.")
        self.assertIn("USER appuser", content, "Dockerfile must switch to unprivileged user.")
        self.assertIn("uvicorn", content)

    def test_docker_compose_validity_and_services(self):
        """Verifies docker-compose.yml is valid YAML and defines all 3 tier services."""
        compose_path = PROJECT_ROOT / "docker-compose.yml"
        self.assertTrue(compose_path.is_file(), "docker-compose.yml must exist.")

        with open(compose_path, "r", encoding="utf-8") as f:
            compose_data = yaml.safe_load(f)

        self.assertIn("services", compose_data)
        services = compose_data["services"]

        # 1. Database tier
        self.assertIn("db", services)
        self.assertIn("postgres:15-alpine", services["db"]["image"])
        self.assertIn("healthcheck", services["db"])

        # 2. Backend tier
        self.assertIn("backend", services)
        self.assertEqual(services["backend"]["build"]["dockerfile"], "backend/Dockerfile")
        self.assertIn("db", services["backend"]["depends_on"])

        # 3. Nginx edge proxy tier
        self.assertIn("nginx", services)
        self.assertIn("nginx:alpine", services["nginx"]["image"])
        self.assertIn("backend", services["nginx"]["depends_on"])

        # 4. Volumes and Networks
        self.assertIn("volumes", compose_data)
        self.assertIn("postgres_data", compose_data["volumes"])
        self.assertIn("networks", compose_data)
        self.assertIn("ai_os_net", compose_data["networks"])

    def test_nginx_proxy_configuration(self):
        """Verifies docker/nginx.conf contains valid reverse proxy directives and headers."""
        nginx_path = PROJECT_ROOT / "docker" / "nginx.conf"
        self.assertTrue(nginx_path.is_file(), "docker/nginx.conf must exist.")

        content = nginx_path.read_text(encoding="utf-8")
        self.assertIn("upstream backend_service", content)
        self.assertIn("backend:8000", content)
        self.assertIn("location /api/", content)
        self.assertIn("location /dashboard", content)
        self.assertIn("limit_req_zone", content)
        self.assertIn("gzip on", content)
        self.assertIn("X-Frame-Options", content)

    def test_docker_environment_template(self):
        """Verifies .env.docker defines production variables for container networking."""
        env_docker_path = PROJECT_ROOT / ".env.docker"
        self.assertTrue(env_docker_path.is_file(), ".env.docker must exist.")

        content = env_docker_path.read_text(encoding="utf-8")
        self.assertIn("DATABASE_URL=postgresql://", content)
        self.assertIn("POSTGRES_USER=", content)
        self.assertIn("POSTGRES_PASSWORD=", content)
        self.assertIn("SECRET_KEY=", content)
        self.assertIn("AGENT_INGESTION_KEY=", content)


if __name__ == "__main__":
    unittest.main()

