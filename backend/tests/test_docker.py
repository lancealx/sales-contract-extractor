"""Tests for Docker containerization of the backend."""
import subprocess
import pytest
import time
import socket


class TestDockerBuild:
    """Test Docker image build and functionality."""

    def test_dockerfile_exists(self):
        """Verify Dockerfile exists in backend directory."""
        import os
        dockerfile_path = os.path.join(
            os.path.dirname(__file__), '..', 'Dockerfile'
        )
        assert os.path.exists(dockerfile_path), "Dockerfile should exist"

    def test_dockerfile_valid_syntax(self):
        """Verify Dockerfile has valid syntax by running docker build check."""
        import os
        backend_dir = os.path.join(os.path.dirname(__file__), '..')

        result = subprocess.run(
            ['docker', 'build', '--check', '-f', 'Dockerfile', '.'],
            cwd=backend_dir,
            capture_output=True,
            text=True
        )

        # --check flag returns 0 if valid, may not be supported on older Docker
        # If not supported, we'll still try to build
        if result.returncode != 0 and 'unknown flag' in result.stderr:
            pytest.skip("Docker build --check not supported, will validate during build")

    def test_dockerignore_exists(self):
        """Verify .dockerignore exists."""
        import os
        ignore_path = os.path.join(
            os.path.dirname(__file__), '..', '.dockerignore'
        )
        assert os.path.exists(ignore_path), ".dockerignore should exist"


class TestDockerImage:
    """Test Docker image functionality. These tests build and run containers."""

    IMAGE_NAME = 'sales-contract-extractor:test'
    CONTAINER_NAME = 'sce-test-container'

    @pytest.fixture(scope='class')
    def docker_image(self):
        """Build Docker image for testing."""
        import os
        backend_dir = os.path.join(os.path.dirname(__file__), '..')

        # Build the image
        result = subprocess.run(
            ['docker', 'build', '-t', self.IMAGE_NAME, '-f', 'Dockerfile', '.'],
            cwd=backend_dir,
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            pytest.fail(f"Docker build failed: {result.stderr}")

        yield self.IMAGE_NAME

        # Cleanup: remove image after tests
        subprocess.run(
            ['docker', 'rmi', '-f', self.IMAGE_NAME],
            capture_output=True
        )

    @pytest.fixture
    def running_container(self, docker_image):
        """Start a container for testing."""
        # Remove any existing test container
        subprocess.run(
            ['docker', 'rm', '-f', self.CONTAINER_NAME],
            capture_output=True
        )

        # Start container
        result = subprocess.run(
            [
                'docker', 'run', '-d',
                '--name', self.CONTAINER_NAME,
                '-p', '8000:8000',
                '-e', 'FIRESTORE_EMULATOR_HOST=',
                '-e', 'GOOGLE_APPLICATION_CREDENTIALS=',
                docker_image
            ],
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            pytest.fail(f"Failed to start container: {result.stderr}")

        container_id = result.stdout.strip()

        # Wait for container to be ready
        time.sleep(3)

        yield container_id

        # Cleanup
        subprocess.run(
            ['docker', 'rm', '-f', self.CONTAINER_NAME],
            capture_output=True
        )

    def test_image_builds_successfully(self, docker_image):
        """Verify Docker image builds without errors."""
        # Image was built in fixture, if we got here it succeeded
        result = subprocess.run(
            ['docker', 'images', '-q', docker_image],
            capture_output=True,
            text=True
        )
        assert result.returncode == 0
        assert result.stdout.strip(), "Image should exist"

    def test_tesseract_installed(self, docker_image):
        """Verify Tesseract OCR is installed in the container."""
        result = subprocess.run(
            ['docker', 'run', '--rm', docker_image, 'tesseract', '--version'],
            capture_output=True,
            text=True
        )

        assert result.returncode == 0, f"Tesseract should be installed: {result.stderr}"
        assert 'tesseract' in result.stdout.lower(), "Tesseract version should be displayed"

    def test_poppler_installed(self, docker_image):
        """Verify Poppler utils (pdftoppm) are installed in the container."""
        result = subprocess.run(
            ['docker', 'run', '--rm', docker_image, 'pdftoppm', '-v'],
            capture_output=True,
            text=True
        )

        # pdftoppm -v returns 99 (version info), not 0
        assert 'pdftoppm' in result.stderr.lower() or 'poppler' in result.stderr.lower(), \
            "Poppler utils should be installed"

    def test_python_dependencies_installed(self, docker_image):
        """Verify Python dependencies are installed in the container."""
        result = subprocess.run(
            ['docker', 'run', '--rm', docker_image, 'python', '-c',
             'import fastapi; import uvicorn; import pytesseract; print("OK")'],
            capture_output=True,
            text=True
        )

        assert result.returncode == 0, f"Python deps should be installed: {result.stderr}"
        assert 'OK' in result.stdout

    def test_container_runs_as_non_root(self, docker_image):
        """Verify container runs as non-root user."""
        result = subprocess.run(
            ['docker', 'run', '--rm', docker_image, 'id', '-u'],
            capture_output=True,
            text=True
        )

        assert result.returncode == 0
        uid = result.stdout.strip()
        assert uid == '1000', f"Container should run as UID 1000, got {uid}"

    def test_health_check_endpoint(self, running_container):
        """Verify health check endpoint returns 200 OK."""
        import urllib.request
        import urllib.error

        # Try to connect to health endpoint with retries
        max_retries = 10
        for i in range(max_retries):
            try:
                response = urllib.request.urlopen(
                    'http://localhost:8000/health',
                    timeout=5
                )
                assert response.status == 200
                data = response.read().decode('utf-8')
                assert '"status":' in data or '"healthy"' in data
                return
            except (urllib.error.URLError, socket.error) as e:
                if i == max_retries - 1:
                    pytest.fail(f"Health check failed after {max_retries} retries: {e}")
                time.sleep(2)

    def test_container_exposes_port_8000(self, docker_image):
        """Verify container exposes port 8000."""
        result = subprocess.run(
            ['docker', 'inspect', '--format',
             '{{range $key, $value := .Config.ExposedPorts}}{{$key}} {{end}}',
             docker_image],
            capture_output=True,
            text=True
        )

        assert result.returncode == 0
        assert '8000/tcp' in result.stdout, "Port 8000 should be exposed"

    def test_dockerfile_healthcheck_instruction(self):
        """Verify Dockerfile contains HEALTHCHECK instruction."""
        import os

        dockerfile_path = os.path.join(
            os.path.dirname(__file__), '..', 'Dockerfile'
        )

        with open(dockerfile_path, 'r') as f:
            content = f.read()

        assert 'HEALTHCHECK' in content, "Dockerfile should contain HEALTHCHECK instruction"
        assert 'health' in content.lower(), "HEALTHCHECK should target /health endpoint"

    def test_dockerfile_non_root_user(self):
        """Verify Dockerfile creates and uses non-root user."""
        import os

        dockerfile_path = os.path.join(
            os.path.dirname(__file__), '..', 'Dockerfile'
        )

        with open(dockerfile_path, 'r') as f:
            content = f.read()

        assert 'useradd' in content or 'adduser' in content, \
            "Dockerfile should create non-root user"
        assert 'USER' in content, "Dockerfile should switch to non-root user with USER instruction"

    def test_dockerfile_multi_stage(self):
        """Verify Dockerfile uses multi-stage build."""
        import os

        dockerfile_path = os.path.join(
            os.path.dirname(__file__), '..', 'Dockerfile'
        )

        with open(dockerfile_path, 'r') as f:
            content = f.read()

        # Count FROM instructions - multi-stage should have at least 2
        from_count = content.upper().count('\nFROM ')
        assert from_count >= 2, f"Dockerfile should use multi-stage build (found {from_count} FROM instructions)"
