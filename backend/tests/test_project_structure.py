"""Tests for project structure validation."""
import os
import subprocess
import tomllib
from pathlib import Path

# Project root (parent of backend directory)
PROJECT_ROOT = Path(__file__).parent.parent.parent


def test_backend_directory_exists():
    """Backend directory exists with proper structure."""
    backend_dir = PROJECT_ROOT / "backend"
    assert backend_dir.exists(), "Backend directory should exist"
    assert backend_dir.is_dir(), "Backend should be a directory"
    
    # Key subdirectories
    assert (backend_dir / "src").exists(), "Backend src directory should exist"
    assert (backend_dir / "tests").exists(), "Backend tests directory should exist"


def test_pyproject_toml_exists():
    """pyproject.toml exists with FastAPI dependency."""
    pyproject_path = PROJECT_ROOT / "backend" / "pyproject.toml"
    assert pyproject_path.exists(), "pyproject.toml should exist"
    
    # Parse and verify content
    with open(pyproject_path, "rb") as f:
        config = tomllib.load(f)
    
    assert "project" in config, "Should have project section"
    assert "dependencies" in config["project"], "Should have dependencies"
    
    deps = config["project"]["dependencies"]
    fastapi_found = any("fastapi" in dep.lower() for dep in deps)
    assert fastapi_found, "Should have FastAPI dependency"


def test_frontend_directory_exists():
    """Frontend directory exists with proper structure."""
    frontend_dir = PROJECT_ROOT / "frontend"
    assert frontend_dir.exists(), "Frontend directory should exist"
    assert frontend_dir.is_dir(), "Frontend should be a directory"
    
    # Key files
    assert (frontend_dir / "package.json").exists(), "package.json should exist"
    assert (frontend_dir / "tsconfig.json").exists(), "tsconfig.json should exist"
    assert (frontend_dir / "vite.config.ts").exists(), "vite.config.ts should exist"
    assert (frontend_dir / "index.html").exists(), "index.html should exist"


def test_frontend_package_json():
    """Frontend package.json has React, TypeScript, and Vite."""
    package_path = PROJECT_ROOT / "frontend" / "package.json"
    assert package_path.exists(), "package.json should exist"
    
    import json
    with open(package_path) as f:
        package = json.load(f)
    
    # Check scripts
    assert "dev" in package.get("scripts", {}), "Should have dev script"
    assert "build" in package.get("scripts", {}), "Should have build script"
    
    # Check dependencies
    deps = package.get("dependencies", {})
    assert "react" in deps, "Should have React dependency"
    assert "react-dom" in deps, "Should have React DOM dependency"
    assert "react-router-dom" in deps, "Should have React Router dependency"
    
    # Check dev dependencies
    dev_deps = package.get("devDependencies", {})
    assert "typescript" in dev_deps, "Should have TypeScript"
    assert "vite" in dev_deps, "Should have Vite"
    assert "@vitejs/plugin-react" in dev_deps, "Should have Vite React plugin"


def test_shared_types_directory_exists():
    """Shared types directory exists with TypeScript definitions."""
    types_dir = PROJECT_ROOT / "packages" / "types"
    assert types_dir.exists(), "packages/types directory should exist"
    assert types_dir.is_dir(), "types should be a directory"
    
    # Key files
    assert (types_dir / "package.json").exists(), "types package.json should exist"
    assert (types_dir / "tsconfig.json").exists(), "types tsconfig.json should exist"
    assert (types_dir / "src" / "index.ts").exists(), "types index.ts should exist"


def test_shared_types_content():
    """Shared types has contract type definitions."""
    types_file = PROJECT_ROOT / "packages" / "types" / "src" / "index.ts"
    assert types_file.exists(), "types/index.ts should exist"
    
    content = types_file.read_text()
    
    # Key types should be defined
    assert "export interface Contract" in content, "Should export Contract interface"
    assert "export interface Party" in content, "Should export Party interface"
    assert "export interface Property" in content, "Should export Property interface"
    assert "export interface ExtractionResult" in content, "Should export ExtractionResult interface"


def test_readme_exists():
    """README.md exists with setup instructions."""
    readme_path = PROJECT_ROOT / "README.md"
    assert readme_path.exists(), "README.md should exist"
    
    content = readme_path.read_text()
    
    # Should have key sections
    assert "# Sales Contract Extractor" in content, "Should have title"
    assert "## Quick Start" in content or "## Setup" in content, "Should have setup section"
    assert "backend" in content.lower(), "Should mention backend"
    assert "frontend" in content.lower(), "Should mention frontend"


def test_env_example_exists():
    """.env.example file exists with environment variables."""
    env_path = PROJECT_ROOT / ".env.example"
    assert env_path.exists(), ".env.example should exist"
    
    content = env_path.read_text()
    
    # Should have key environment variables
    assert "GOOGLE_CLOUD_PROJECT" in content, "Should have GCP project var"
    assert "OPENAI_API_KEY" in content, "Should have OpenAI API key var"


def test_gitignore_exists():
    """.gitignore exists with proper entries."""
    gitignore_path = PROJECT_ROOT / ".gitignore"
    assert gitignore_path.exists(), ".gitignore should exist"
    
    content = gitignore_path.read_text()
    
    # Should ignore common files
    assert "node_modules/" in content, "Should ignore node_modules"
    assert "__pycache__/" in content, "Should ignore __pycache__"
    assert ".env" in content, "Should ignore .env"
    assert "venv/" in content or "env/" in content, "Should ignore venv"


def test_root_package_json():
    """Root package.json has workspace configuration."""
    package_path = PROJECT_ROOT / "package.json"
    assert package_path.exists(), "Root package.json should exist"
    
    import json
    with open(package_path) as f:
        package = json.load(f)
    
    # Should have workspaces
    assert "workspaces" in package, "Should have workspaces"
    workspaces = package["workspaces"]
    assert "frontend" in workspaces, "Should include frontend in workspaces"
    assert any("packages/" in w for w in workspaces), "Should include packages in workspaces"
    
    # Should have key scripts
    scripts = package.get("scripts", {})
    assert "build" in scripts, "Should have build script"
    assert "test" in scripts, "Should have test script"
    assert "dev" in scripts, "Should have dev script"
