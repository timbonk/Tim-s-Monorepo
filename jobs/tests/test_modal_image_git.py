"""Tests for Modal image builder git and credential configuration.

Verifies that all Modal container images include git and GitHub credential
configuration for installing private GitHub packages (e.g., giga-sdk).

These tests run against the mocked modal module (see conftest.py) and do
not require Modal authentication.
"""

import sys


class TestGitCredentialConstants:
    """Tests for the reusable git credential constants exported from modal_image."""

    def test_git_credential_cmd_uses_gh_pat_env_var(self):
        """GIT_CREDENTIAL_CMD must reference ${GH_PAT} for token injection."""
        from utils.modal_image import GIT_CREDENTIAL_CMD

        assert "${GH_PAT}" in GIT_CREDENTIAL_CMD

    def test_git_credential_cmd_configures_github_url_rewrite(self):
        """GIT_CREDENTIAL_CMD must rewrite github.com URLs to use token auth."""
        from utils.modal_image import GIT_CREDENTIAL_CMD

        assert "git config --global" in GIT_CREDENTIAL_CMD
        assert "x-access-token" in GIT_CREDENTIAL_CMD
        assert "github.com" in GIT_CREDENTIAL_CMD
        assert ".insteadOf" in GIT_CREDENTIAL_CMD

    def test_github_pat_secret_is_not_none(self):
        """GITHUB_PAT_SECRET must be a valid object (from modal.Secret.from_name)."""
        from utils.modal_image import GITHUB_PAT_SECRET

        assert GITHUB_PAT_SECRET is not None


class TestCreateBaseJobsImage:
    """Tests for create_base_jobs_image() -- used by 10+ job deployments."""

    def setup_method(self):
        """Reset modal mock call records before each test."""
        self.mock_modal = sys.modules["modal"]
        self.mock_modal.reset_mock()

    def _call_and_get_chain(self):
        """Call create_base_jobs_image and return key mock chain nodes."""
        from utils.modal_image import create_base_jobs_image

        create_base_jobs_image()

        debian_slim = self.mock_modal.Image.debian_slim.return_value
        after_apt = debian_slim.apt_install.return_value
        after_add_dir = after_apt.add_local_dir.return_value
        after_add_file = after_add_dir.add_local_file.return_value
        return {
            "debian_slim": debian_slim,
            "after_apt": after_apt,
            "after_add_dir": after_add_dir,
            "after_add_file": after_add_file,
        }

    def test_starts_from_debian_slim(self):
        """Image must start from debian_slim base."""
        from utils.modal_image import create_base_jobs_image

        self.mock_modal.reset_mock()
        create_base_jobs_image()
        self.mock_modal.Image.debian_slim.assert_called_once()

    def test_installs_git_via_apt(self):
        """Image must apt_install git so pip can clone git+https packages."""
        chain = self._call_and_get_chain()
        chain["debian_slim"].apt_install.assert_called_once_with("git")

    def test_copies_shared_dir_to_opt_shared(self):
        """Image must copy shared/ to /opt/shared."""
        chain = self._call_and_get_chain()
        chain["after_apt"].add_local_dir.assert_called_once()
        _, kwargs = chain["after_apt"].add_local_dir.call_args
        assert kwargs["remote_path"] == "/opt/shared"
        assert kwargs["copy"] is True

    def test_copies_requirements_file(self):
        """Image must copy requirements.txt to /tmp/requirements.txt."""
        chain = self._call_and_get_chain()
        chain["after_add_dir"].add_local_file.assert_called_once()
        _, kwargs = chain["after_add_dir"].add_local_file.call_args
        assert kwargs["remote_path"] == "/tmp/requirements.txt"

    def test_run_commands_includes_git_credential_config(self):
        """run_commands must include git credential config as first command."""
        from utils.modal_image import GIT_CREDENTIAL_CMD

        chain = self._call_and_get_chain()
        chain["after_add_file"].run_commands.assert_called_once()
        args, _ = chain["after_add_file"].run_commands.call_args
        assert args[0] == GIT_CREDENTIAL_CMD

    def test_run_commands_includes_sed_rewrite(self):
        """run_commands must include sed to rewrite shared path."""
        chain = self._call_and_get_chain()
        args, _ = chain["after_add_file"].run_commands.call_args
        assert any("sed" in cmd and "/opt/shared" in cmd for cmd in args)

    def test_run_commands_includes_pip_install(self):
        """run_commands must include pip install."""
        chain = self._call_and_get_chain()
        args, _ = chain["after_add_file"].run_commands.call_args
        assert any("pip install -r /tmp/reqs.txt" in cmd for cmd in args)

    def test_run_commands_passes_github_pat_secret(self):
        """run_commands must pass a secret for GH_PAT env var."""
        from utils.modal_image import GITHUB_PAT_SECRET

        chain = self._call_and_get_chain()
        _, kwargs = chain["after_add_file"].run_commands.call_args
        assert "secrets" in kwargs
        assert GITHUB_PAT_SECRET in kwargs["secrets"]

    def test_credential_config_before_pip_install(self):
        """Git credential config MUST execute before pip install (ordering matters)."""
        from utils.modal_image import GIT_CREDENTIAL_CMD

        chain = self._call_and_get_chain()
        args, _ = chain["after_add_file"].run_commands.call_args
        cmd_list = list(args)

        git_config_idx = cmd_list.index(GIT_CREDENTIAL_CMD)
        pip_idx = next(i for i, c in enumerate(cmd_list) if "pip install" in c)
        assert git_config_idx < pip_idx, "git credential config must run before pip install"

    def test_gitconfig_cleaned_up_after_pip_install(self):
        """~/.gitconfig must be removed after pip install to avoid leaking PAT in image layer."""
        chain = self._call_and_get_chain()
        args, _ = chain["after_add_file"].run_commands.call_args
        cmd_list = list(args)

        pip_idx = next(i for i, c in enumerate(cmd_list) if "pip install" in c)
        cleanup_idx = next(i for i, c in enumerate(cmd_list) if "rm" in c and ".gitconfig" in c)
        assert cleanup_idx > pip_idx, "gitconfig cleanup must run after pip install"

    def test_custom_requirements_file(self):
        """create_base_jobs_image with custom requirements_file uses that path."""
        from utils.modal_image import create_base_jobs_image

        create_base_jobs_image(requirements_file="ui_tests/requirements.txt")

        debian_slim = self.mock_modal.Image.debian_slim.return_value
        after_apt = debian_slim.apt_install.return_value
        after_add_dir = after_apt.add_local_dir.return_value
        after_add_dir.add_local_file.assert_called_once()
        args, _ = after_add_dir.add_local_file.call_args
        local_path = str(args[0])
        assert local_path.endswith("ui_tests/requirements.txt")
