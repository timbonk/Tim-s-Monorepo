"""
Re-export all views for backward compatibility.
This allows existing imports like 'from agents.views import create_agent_template'
to keep working without changes.
"""

from agents.views.agent_views import (
    add_approval,
    copy_agent_to_draft,
    create_agent_template,
    create_agent_version,
    create_new_version,
    delete_agent,
    delete_document,
    duplicate_agent,
    get_agent,
    get_agent_no_auth,
    get_all_agent_versions,
    get_all_agents_for_template,
    get_all_templates,
    get_latest_agent,
    make_agent_live,
    publish_agent,
    remove_approval,
    request_approval,
    reset_approvals,
    get_agents_with_stale_timeout,
    run_code_block,
    attach_post_conversation_ref,
    detach_post_conversation_ref,
    pull_latest_post_conversation,
    attach_executable_block_ref,
    detach_executable_block_ref,
    pull_latest_executable_block,
    unlock_agent,
    update_agent,
    upload_policy,
)
from agents.views.diff_views import (
    generate_commit_message,
)
from agents.views.mobile_number_views import (
    create_mobile_number,
    create_whatsapp_sender,
    delete_mobile_number,
    get_available_mobile_numbers,
    get_mobile_numbers,
    get_outbound_trunk_id,
    get_rolling_mobile_number,
    get_twilio_config,
    get_whatsapp_sender_status,
    update_mobile_number,
)
from agents.views.policy_views import (
    update_contradiction_status,
    update_policy,
    update_system_prompt_status,
)
from agents.views.test_views import (
    add_test_case,
    copy_test_cases,
    create_test_case,
    delete_test_case,
    delete_test_results,
    get_llm_models,
    get_test_cases,
    get_test_results,
    get_test_suite_run_detail,
    get_test_suite_runs,
    remove_test_case_assignment,
    run_regression,
    run_tests,
    stop_tests,
    update_test_case,
    publish_test_case,
    update_test_results,
)
from agents.views.tools_views import (
    tools_atlas_init,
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
    tools_dry_run_custom_fields,
)
from agents.views.voice_views import (
    get_room_id,
    get_stt_language_support,
    get_ticket_status,
)

# Shared code views
from agents.views.shared_code_views import (
    create_template as create_shared_code_template,
    create_version as create_shared_code_version,
    publish_version as publish_shared_code_version,
    list_templates as list_shared_code_templates,
    list_versions as list_shared_code_versions,
    get_template as get_shared_code_template,
    update_version as update_shared_code_version,
)
# Shared Policies (re-export)
from agents.views.shared_policies_views import (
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
)
