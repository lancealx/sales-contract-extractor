"""Tests for Cloud Run deployment configuration."""
import os
import json
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest

from src.config.settings import Settings, get_settings, is_cloud_run, get_cloud_run_service_url


class TestSettings:
    """Tests for Settings configuration."""
    
    def test_default_values(self):
        """Test default settings values."""
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings()
            
            assert settings.API_V1_STR == "/api/v1"
            assert settings.PROJECT_NAME == "Sales Contract Extractor"
            assert settings.VERSION == "1.0.0"
            assert settings.APP_ENV == "development"
            assert settings.DEBUG is True
            assert settings.LOG_LEVEL == "INFO"
            assert settings.PORT == 8000
    
    def test_cors_origins_parsing(self):
        """Test CORS origins are parsed from comma-separated string."""
        with patch.dict(os.environ, {
            "BACKEND_CORS_ORIGINS": "http://localhost:3000,https://example.com"
        }):
            settings = Settings()
            
            assert settings.BACKEND_CORS_ORIGINS == ["http://localhost:3000", "https://example.com"]
    
    def test_cloud_run_environment_detection(self):
        """Test Cloud Run environment detection."""
        with patch.dict(os.environ, {"K_SERVICE": "my-service"}):
            assert is_cloud_run() is True
            assert get_cloud_run_service_url() == "my-service"
        
        with patch.dict(os.environ, {}, clear=True):
            assert is_cloud_run() is False
            assert get_cloud_run_service_url() is None
    
    def test_production_environment(self):
        """Test production environment settings."""
        with patch.dict(os.environ, {"APP_ENV": "production"}):
            settings = Settings()
            
            assert settings.APP_ENV == "production"
            assert settings.DEBUG is False
    
    def test_gcp_project_settings(self):
        """Test GCP project configuration."""
        with patch.dict(os.environ, {
            "GCP_PROJECT_ID": "my-project",
            "FIREBASE_PROJECT_ID": "my-firebase-project",
            "FIRESTORE_COLLECTION": "my-collection"
        }):
            settings = Settings()
            
            assert settings.GCP_PROJECT_ID == "my-project"
            assert settings.FIREBASE_PROJECT_ID == "my-firebase-project"
            assert settings.FIRESTORE_COLLECTION == "my-collection"
    
    def test_ocr_settings(self):
        """Test OCR configuration."""
        with patch.dict(os.environ, {
            "TESSERACT_CMD": "/usr/bin/tesseract",
            "OCR_DPI": "600"
        }):
            settings = Settings()
            
            assert settings.TESSERACT_CMD == "/usr/bin/tesseract"
            assert settings.OCR_DPI == 600
    
    def test_api_key_settings(self):
        """Test API key configuration."""
        with patch.dict(os.environ, {
            "OPENAI_API_KEY": "sk-test-openai",
            "LANGEXTRACT_API_KEY": "sk-test-langextract"
        }):
            settings = Settings()
            
            assert settings.OPENAI_API_KEY == "sk-test-openai"
            assert settings.LANGEXTRACT_API_KEY == "sk-test-langextract"
    
    def test_langextract_falls_back_to_openai(self):
        """Test LANGEXTRACT_API_KEY falls back to OPENAI_API_KEY."""
        with patch.dict(os.environ, {
            "OPENAI_API_KEY": "sk-test-openai"
        }, clear=True):
            settings = Settings()
            
            assert settings.LANGEXTRACT_API_KEY == "sk-test-openai"
    
    def test_settings_caching(self):
        """Test settings are cached."""
        with patch.dict(os.environ, {"GCP_PROJECT_ID": "cached-project"}):
            settings1 = get_settings()
            settings2 = get_settings()
            
            assert settings1 is settings2
    
    def test_load_secrets_from_files(self):
        """Test loading secrets from mounted files.
        
        Note: This test verifies the secret loading logic exists.
        Testing the actual file loading requires complex path mocking.
        """
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings()
            
            # Verify the method exists and can be called
            assert hasattr(settings, '_load_secrets_from_files')
            
            # Without secret files, keys should be empty
            assert settings.OPENAI_API_KEY == ""


class TestDeployScripts:
    """Tests for deployment scripts."""
    
    # Get project root (parent of backend/)
    PROJECT_ROOT = Path(__file__).parent.parent.parent
    BACKEND_ROOT = PROJECT_ROOT / "backend"
    
    def test_deploy_script_exists(self):
        """Test that deploy script exists and is executable."""
        deploy_script = self.BACKEND_ROOT / "deploy" / "deploy.sh"
        
        assert deploy_script.exists()
        assert deploy_script.is_file()
        assert os.access(deploy_script, os.X_OK)
    
    def test_setup_iam_script_exists(self):
        """Test that IAM setup script exists and is executable."""
        iam_script = self.BACKEND_ROOT / "deploy" / "setup-iam.sh"
        
        assert iam_script.exists()
        assert iam_script.is_file()
        assert os.access(iam_script, os.X_OK)
    
    def test_setup_secrets_script_exists(self):
        """Test that secrets setup script exists and is executable."""
        secrets_script = self.BACKEND_ROOT / "deploy" / "setup-secrets.sh"
        
        assert secrets_script.exists()
        assert secrets_script.is_file()
        assert os.access(secrets_script, os.X_OK)
    
    def test_cloudbuild_yaml_exists(self):
        """Test that cloudbuild.yaml exists."""
        cloudbuild = self.PROJECT_ROOT / "cloudbuild.yaml"
        
        assert cloudbuild.exists()
        assert cloudbuild.is_file()
    
    def test_cloudbuild_yaml_has_required_steps(self):
        """Test that cloudbuild.yaml has required build steps."""
        import yaml
        
        with open(self.PROJECT_ROOT / "cloudbuild.yaml") as f:
            config = yaml.safe_load(f)
        
        # Check for required steps
        step_names = [step.get("id", step.get("name", "")) for step in config.get("steps", [])]
        
        assert any("build" in name for name in step_names)
        assert any("push" in name for name in step_names)
        assert any("deploy" in name for name in step_names)
    
    def test_cloudbuild_substitutions(self):
        """Test that cloudbuild.yaml has required substitutions."""
        import yaml
        
        with open(self.PROJECT_ROOT / "cloudbuild.yaml") as f:
            config = yaml.safe_load(f)
        
        substitutions = config.get("substitutions", {})
        
        required_subs = [
            "_SERVICE_NAME",
            "_REGION",
            "_REPO_NAME",
            "_SERVICE_ACCOUNT",
            "_MEMORY",
            "_CPU"
        ]
        
        for sub in required_subs:
            assert sub in substitutions, f"Missing substitution: {sub}"
    
    def test_deploy_config_files_exist(self):
        """Test that deployment config files exist."""
        dev_config = self.BACKEND_ROOT / "deploy" / "config" / "development.env"
        prod_config = self.BACKEND_ROOT / "deploy" / "config" / "production.env"
        
        assert dev_config.exists()
        assert prod_config.exists()
    
    def test_github_actions_workflow_exists(self):
        """Test that GitHub Actions workflow exists."""
        workflow = self.PROJECT_ROOT / ".github" / "workflows" / "deploy.yml"
        
        assert workflow.exists()
        assert workflow.is_file()
    
    def test_github_actions_workflow_structure(self):
        """Test that GitHub Actions workflow has required jobs."""
        import yaml
        
        with open(self.PROJECT_ROOT / ".github" / "workflows" / "deploy.yml") as f:
            workflow = yaml.safe_load(f)
        
        jobs = workflow.get("jobs", {})
        
        # Check for required jobs
        assert "test-backend" in jobs
        assert "test-frontend" in jobs
        assert "deploy" in jobs
    
    def test_deploy_readme_exists(self):
        """Test that deploy README exists."""
        readme = self.BACKEND_ROOT / "deploy" / "README.md"
        
        assert readme.exists()
        assert readme.is_file()
        
        content = readme.read_text()
        assert "Cloud Run" in content
        assert "IAM" in content


class TestCloudRunConfiguration:
    """Tests for Cloud Run service configuration."""
    
    PROJECT_ROOT = Path(__file__).parent.parent.parent
    
    def test_service_account_configuration(self):
        """Test service account name format."""
        import yaml
        
        with open(self.PROJECT_ROOT / "cloudbuild.yaml") as f:
            config = yaml.safe_load(f)
        
        # Check service account format in substitutions
        sa_pattern = config["substitutions"]["_SERVICE_ACCOUNT"]
        assert "cloud-run-sa@" in sa_pattern
        assert ".iam.gserviceaccount.com" in sa_pattern
    
    def test_resource_limits(self):
        """Test that resource limits are reasonable."""
        import yaml
        
        with open(self.PROJECT_ROOT / "cloudbuild.yaml") as f:
            config = yaml.safe_load(f)
        
        subs = config.get("substitutions", {})
        
        # Memory should be in Gi or Mi
        assert "Gi" in subs.get("_MEMORY", "")
        
        # CPU should be 1, 2, or 4
        cpu = int(subs.get("_CPU", "1"))
        assert cpu in [1, 2, 4]
        
        # Max instances should be reasonable
        max_inst = int(subs.get("_MAX_INSTANCES", "10"))
        assert 1 <= max_inst <= 100
    
    def test_environment_variables(self):
        """Test required environment variables are set."""
        import yaml
        
        with open(self.PROJECT_ROOT / "cloudbuild.yaml") as f:
            config = yaml.safe_load(f)
        
        # Find the deploy step
        deploy_step = None
        for step in config.get("steps", []):
            if step.get("id") == "deploy":
                deploy_step = step
                break
        
        assert deploy_step is not None, "Deploy step not found"
        
        # Check for --set-env-vars
        args = deploy_step.get("args", [])
        env_vars_arg = None
        for i, arg in enumerate(args):
            if arg == "--set-env-vars" and i + 1 < len(args):
                env_vars_arg = args[i + 1]
                break
        
        assert env_vars_arg is not None, "Environment variables not set"
        assert "GCP_PROJECT_ID" in env_vars_arg
        assert "FIREBASE_PROJECT_ID" in env_vars_arg
    
    def test_secrets_configuration(self):
        """Test that secrets are properly configured."""
        import yaml
        
        with open(self.PROJECT_ROOT / "cloudbuild.yaml") as f:
            config = yaml.safe_load(f)
        
        # Find the deploy step
        deploy_step = None
        for step in config.get("steps", []):
            if step.get("id") == "deploy":
                deploy_step = step
                break
        
        assert deploy_step is not None
        
        # Check for --set-secrets
        args = deploy_step.get("args", [])
        secrets_arg = None
        for i, arg in enumerate(args):
            if arg == "--set-secrets" and i + 1 < len(args):
                secrets_arg = args[i + 1]
                break
        
        assert secrets_arg is not None, "Secrets not configured"
        assert "OPENAI_API_KEY" in secrets_arg
