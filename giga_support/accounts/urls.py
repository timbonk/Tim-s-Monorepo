from django.urls import path

from accounts.views import (
    whoami,
    get_configs,
    get_all_org_configs,
    fetch_memories,
    update_memory,
    get_org_config,
    get_team_by_github_repo,
    get_whitelisted_ips,
    get_my_teams,
    get_team_members,
    get_teams,
    get_team_memberships,
    create_team,
    delete_team,
    add_team_member,
    remove_team_member,
    update_team,
    sync_team_to_git,
    pull_from_git,
    get_git_sync_job_status,
    get_team_repo_info,
    validate_team_membership,
)

urlpatterns = [
    path('whoami', whoami, name='whoami'),
    path('configs', get_configs, name='get_configs'),
    path('get_all_org_configs', get_all_org_configs, name='get_all_org_configs'),
    path('get_org_config', get_org_config, name='get_org_config'),
    path('get_team_by_github_repo', get_team_by_github_repo, name='get_team_by_github_repo'),
    path('fetch_memories', fetch_memories, name='fetch_memories'),
    path('update_memory', update_memory, name='update_memory'),
    path('get_whitelisted_ips', get_whitelisted_ips, name='get_whitelisted_ips'),
    # Team endpoints following existing pattern
    path('get_my_teams', get_my_teams, name='get_my_teams'),
    path('get_team_members', get_team_members, name='get_team_members'),
    path('get_teams', get_teams, name='get_teams'),
    path('get_team_memberships', get_team_memberships, name='get_team_memberships'),
    path('get_team_repo_info', get_team_repo_info, name='get_team_repo_info'),
    # Mutations
    path('create_team', create_team, name='create_team'),
    path('delete_team', delete_team, name='delete_team'),
    path('add_team_member', add_team_member, name='add_team_member'),
    path('remove_team_member', remove_team_member, name='remove_team_member'),
    path('update_team', update_team, name='update_team'),
    # Git sync endpoints (push = export to git, pull = import from git)
    path('push_to_git', sync_team_to_git, name='push_to_git'),
    path('pull_from_git', pull_from_git, name='pull_from_git'),
    path('get_job_status', get_git_sync_job_status, name='get_job_status'),
    # Service-to-service
    path('validate_team_membership', validate_team_membership, name='validate_team_membership'),
]
