from django.urls import path

from agents.views import (
    add_approval,
    add_test_case,
    copy_agent_to_draft,
    copy_test_cases,
    create_agent_template,
    create_agent_version,
    create_mobile_number,
    create_new_version,
    create_test_case,
    create_whatsapp_sender,
    delete_agent,
    delete_document,
    delete_mobile_number,
    delete_test_case,
    delete_test_results,
    remove_test_case_assignment,
    duplicate_agent,
    generate_commit_message,
    get_agent,
    get_agent_no_auth,
    get_all_agent_versions,
    get_all_agents_for_template,
    get_all_templates,
    get_available_mobile_numbers,
    get_latest_agent,
    get_llm_models,
    get_mobile_numbers,
    get_outbound_trunk_id,
    get_rolling_mobile_number,
    get_room_id,
    get_test_cases,
    get_test_results,
    get_test_suite_run_detail,
    get_test_suite_runs,
    get_ticket_status,
    get_twilio_config,
    get_stt_language_support,
    get_whatsapp_sender_status,
    make_agent_live,
    publish_agent,
    remove_approval,
    request_approval,
    reset_approvals,
    get_agents_with_stale_timeout,
    run_code_block,
    run_regression,
    run_tests,
    stop_tests,
    tools_atlas_init,
    tools_dry_run_custom_fields,
    tools_get_agent_canvas_context,
    tools_get_agent_context,
    tools_get_code,
    tools_get_executable_blocks,
    tools_get_policy,
    tools_get_policy_diffs,
    tools_get_policy_files,
    tools_get_results_by_ids,
    tools_get_results_for_suite,
    tools_get_staged_changes,
    tools_get_test_cases_by_ids,
    tools_create_test_cases,
    tools_list_test_cases,
    tools_list_test_suite_runs,
    tools_query_elastic,
    tools_run_tests,
    tools_str_replace,
    tools_update_code,
    tools_update_schema,
    # Shared Policies
    shared_policies_list_for_agent,
    shared_policies_attach,
    shared_policies_detach,
    shared_policy_templates_list,
    shared_policy_template_create,
    shared_policy_template_update,
    shared_policy_template_versions,
    shared_policy_template_publish,
    shared_policy_template_delete,
    shared_policy_version_update_computed,
    shared_policy_version_edit,
    unlock_agent,
    update_agent,
    update_contradiction_status,
    update_mobile_number,
    update_policy,
    update_system_prompt_status,
    update_test_case,
    publish_test_case,
    update_test_results,
    upload_policy,
    attach_post_conversation_ref,
    detach_post_conversation_ref,
    pull_latest_post_conversation,
    attach_executable_block_ref,
    detach_executable_block_ref,
    pull_latest_executable_block,
)
from agents.views.changelog_views import add_change_log, get_change_logs
from agents.views.experiment_views import (
    create_or_update_experiment,
    delete_experiment,
    get_experiments,
)
from agents.views.repo_views import export_team_data, import_team_data_view

# Import test creation view separately to avoid circular import inside agents.views package
from agents.views.test_creation_views import (
    generate_test_cases as generate_test_cases_view,
)

# Shared code library views (re-exported with distinct names)
from agents.views import (
    create_shared_code_template,
    create_shared_code_version,
    publish_shared_code_version,
    list_shared_code_templates,
    list_shared_code_versions,
    get_shared_code_template,
    update_shared_code_version,
)

urlpatterns = [
    path('create_template', create_agent_template, name='create_template'),
    path('create_version', create_agent_version, name='create_version'),
    path('get_agent', get_agent, name='get_agent'),
    path('get_agent_no_auth', get_agent_no_auth, name='get_agent_no_auth'),

    path('get_all_templates', get_all_templates, name='get_all_templates'),
    path('get_all_agents_for_template', get_all_agents_for_template, name='get_all_agents_for_template'),
    path('update', update_agent, name='update'),
    path('update_policy', update_policy, name='update_policy'),
    path('update_system_prompt_status', update_system_prompt_status, name='update_system_prompt_status'),
    path('update_contradiction_status', update_contradiction_status, name='update_contradiction_status'),
    path('delete', delete_agent, name='delete'),
    path('publish', publish_agent, name='publish'),
    path('create_new_version', create_new_version, name='create_new_version'),
    path('make_agent_live', make_agent_live, name='make_agent_live'),
    path('copy_agent_to_draft', copy_agent_to_draft, name='copy_agent_to_draft'),
    path('upload_policy', upload_policy, name='upload_policy'),
    path('duplicate_agent', duplicate_agent, name='duplicate_agent'),

    # Internal use
    path('delete_document', delete_document, name='delete_document'),

    # Temp functions
    path('get_latest_agent', get_latest_agent, name='get_latest_agent'),

    # Mobile numbers
    path('create_mobile_number', create_mobile_number, name='create_mobile_number'),
    path('get_available_mobile_numbers', get_available_mobile_numbers, name='get_available_mobile_numbers'),
    path('delete_mobile_number', delete_mobile_number, name='delete_mobile_number'),
    path('get_mobile_numbers', get_mobile_numbers, name='get_mobile_numbers'),
    path('get_rolling_mobile_number', get_rolling_mobile_number, name='get_rolling_mobile_number'),
    path('get_twilio_config', get_twilio_config, name='get_twilio_config'),
    path('update_mobile_number', update_mobile_number, name='update_mobile_number'),
    path('create_whatsapp_sender', create_whatsapp_sender, name='create_whatsapp_sender'),
    path('get_whatsapp_sender_status', get_whatsapp_sender_status, name='get_whatsapp_sender_status'),
    path('get_outbound_trunk_id', get_outbound_trunk_id, name='get_outbound_trunk_id'),
    path('get_ticket_status', get_ticket_status, name='get_ticket_status'),

    # Other
    path('test_results', get_test_results, name='test_results'),
    path('test_suite_runs', get_test_suite_runs, name='test_suite_runs'),
    path('test_suite_run_detail', get_test_suite_run_detail, name='test_suite_run_detail'),
    path('regression/run', run_regression, name='run_regression'),
    path('add_test_case', add_test_case, name='add_test_case'),
    path('create_test_case', create_test_case, name='create_test_case'),
    path('copy_test_cases', copy_test_cases, name='copy_test_cases'),
    path('test_cases', get_test_cases, name='test_cases'),
    path('run_tests', run_tests, name='run_tests'),
    path('stop_tests', stop_tests, name='stop_tests'),
    path('update_test_results', update_test_results, name='update_test_results'),
    path('update_test_case', update_test_case, name='update_test_case'),
    path('publish_test_case', publish_test_case, name='publish_test_case'),
    path('delete_test_case', delete_test_case, name='delete_test_case'),
    path('delete_test_results', delete_test_results, name='delete_test_results'),
    path('remove_test_case_assignment', remove_test_case_assignment, name='remove_test_case_assignment'),
    path('get_room_id', get_room_id, name='get_room_id'),
    path('voice-config/stt-language-support', get_stt_language_support, name='get_stt_language_support'),
    path('get_all_agent_versions', get_all_agent_versions, name='get_all_agent_versions'),

    # Experiment management
    path('get_experiments', get_experiments, name='get_experiments'),
    path('create_or_update_experiment', create_or_update_experiment, name='create_or_update_experiment'),
    path('delete_experiment', delete_experiment, name='delete_experiment'),

    # Code
    path('run_code_block', run_code_block, name='run_code_block'),

    # Post-conversation shared code linking
    path('attach_post_conversation_ref', attach_post_conversation_ref, name='attach_post_conversation_ref'),
    path('detach_post_conversation_ref', detach_post_conversation_ref, name='detach_post_conversation_ref'),
    path('pull_latest_post_conversation', pull_latest_post_conversation, name='pull_latest_post_conversation'),

    # Executable block shared code linking
    path('attach_executable_block_ref', attach_executable_block_ref, name='attach_executable_block_ref'),
    path('detach_executable_block_ref', detach_executable_block_ref, name='detach_executable_block_ref'),
    path('pull_latest_executable_block', pull_latest_executable_block, name='pull_latest_executable_block'),

    # LLM models list
    path('llm_models', get_llm_models, name='llm_models'),
    # New URL route
    path('unlock_agent', unlock_agent, name='unlock_agent'),

    # Diff management
    path('generate_commit_message', generate_commit_message, name='generate_commit_message'),

    # Publish approval
    path('add_approval', add_approval, name='add_approval'),
    path('remove_approval', remove_approval, name='remove_approval'),
    path('request_approval', request_approval, name='request_approval'),
    path('reset_approvals', reset_approvals, name='reset_approvals'),
    path('get_agents_with_stale_timeout', get_agents_with_stale_timeout, name='get_agents_with_stale_timeout'),

    # Changelog
    path('get_change_logs', get_change_logs, name='get_change_logs'),
    path('add_change_log', add_change_log, name='add_change_log'),

    # Test case generation via LLM
    path('generate_test_cases', generate_test_cases_view, name='generate_test_cases'),

    # Shared code endpoints
    path('shared_code/create_template', create_shared_code_template, name='shared_code_create_template'),
    path('shared_code/create_version', create_shared_code_version, name='shared_code_create_version'),
    path('shared_code/publish_version', publish_shared_code_version, name='shared_code_publish_version'),
    path('shared_code/list_templates', list_shared_code_templates, name='shared_code_list_templates'),
    path('shared_code/list_versions', list_shared_code_versions, name='shared_code_list_versions'),
    path('shared_code/get_template', get_shared_code_template, name='shared_code_get_template'),
    path('shared_code/update_version', update_shared_code_version, name='shared_code_update_version'),

    # Tools API (read endpoints)
    path('tools/policy/get', tools_get_policy, name='tools_get_policy'),
    path('tools/policy/files', tools_get_policy_files, name='tools_get_policy_files'),
    path('tools/policy/diffs', tools_get_policy_diffs, name='tools_get_policy_diffs'),
    path('tools/code/staged_changes', tools_get_staged_changes, name='tools_get_staged_changes'),
    path('tools/executable_blocks', tools_get_executable_blocks, name='tools_get_executable_blocks'),

    # Tools API (write endpoints)
    path('tools/str_replace', tools_str_replace, name='tools_str_replace'),
    path('tools/update_code', tools_update_code, name='tools_update_code'),
    path('tools/update_schema', tools_update_schema, name='tools_update_schema'),
    path('tools/get_code', tools_get_code, name='tools_get_code'),

    # Tools API (Atlas Elasticsearch proxy)
    path('tools/query_elastic', tools_query_elastic, name='tools_query_elastic'),
    path('tools/atlas_init', tools_atlas_init, name='tools_atlas_init'),
    path('tools/dry_run_custom_fields', tools_dry_run_custom_fields, name='tools_dry_run_custom_fields'),
    path('tools/get_agent_context', tools_get_agent_context, name='tools_get_agent_context'),
    path('tools/get_agent_canvas_context', tools_get_agent_canvas_context, name='tools_get_agent_canvas_context'),

    # Tools API (tests)
    path('tools/tests/cases', tools_list_test_cases, name='tools_list_test_cases'),
    path('tools/tests/cases/by_ids', tools_get_test_cases_by_ids, name='tools_get_test_cases_by_ids'),
    path('tools/tests/cases/create', tools_create_test_cases, name='tools_create_test_cases'),
    path('tools/tests/suite_runs', tools_list_test_suite_runs, name='tools_list_test_suite_runs'),
    path('tools/tests/results/suite', tools_get_results_for_suite, name='tools_get_results_for_suite'),
    path('tools/tests/results/by_ids', tools_get_results_by_ids, name='tools_get_results_by_ids'),
    path('tools/tests/run', tools_run_tests, name='tools_run_tests'),

    # Shared Policies
    path('shared_policies/list', shared_policies_list_for_agent, name='shared_policies_list_for_agent'),
    path('shared_policies/attach', shared_policies_attach, name='shared_policies_attach'),
    path('shared_policies/detach', shared_policies_detach, name='shared_policies_detach'),
    path('shared_policies/template_list', shared_policy_templates_list, name='shared_policy_templates_list'),
    path('shared_policies/create', shared_policy_template_create, name='shared_policy_template_create'),
    path('shared_policies/update', shared_policy_template_update, name='shared_policy_template_update'),
    path('shared_policies/versions', shared_policy_template_versions, name='shared_policy_template_versions'),
    path('shared_policies/publish', shared_policy_template_publish, name='shared_policy_template_publish'),
    path('shared_policies/delete', shared_policy_template_delete, name='shared_policy_template_delete'),
    path('shared_policies/version/computed', shared_policy_version_update_computed, name='shared_policy_version_update_computed'),
    path('shared_policies/version/edit', shared_policy_version_edit, name='shared_policy_version_edit'),

    # Git sync (service-to-service)
    path('export_team_data', export_team_data, name='export_team_data'),
    path('import_team_data', import_team_data_view, name='import_team_data'),
]
