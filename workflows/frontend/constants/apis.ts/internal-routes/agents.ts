export const AGENTS_DETAIL: string = 'detail';
export const AGENTS_CREATE_TEMPLATE: string = 'create_template';
export const AGENTS_CREATE_VERSION: string = 'create_version';
export const AGENTS_CREATE_NEW_VERSION: string = 'create_new_version';
export const AGENTS_GET_AGENT: string = 'get_agent';
export const AGENTS_GET_AGENT_TEMPLATE: string = 'get_agent_template';
export const AGENTS_GET_ALL_TEMPLATES: string = 'get_all_templates';
export const AGENTS_GET_ALL_AGENTS_FOR_TEMPLATE: string = 'get_all_agents_for_template';
export const AGENTS_UPDATE: string = 'update';
export const AGENTS_AUTO_SAVE: string = 'auto_save';
export const AGENTS_DELETE: string = 'delete';
export const AGENTS_MAKE_AGENT_LIVE: string = 'make_agent_live';
export const AGENTS_GET_PUBLISHED_AGENT: string = 'get_published_agent';
export const AGENTS_GET_LATEST_AGENT: string = 'get_latest_agent';
export const AGENTS_COPY_AGENT_TO_DRAFT: string = 'copy_agent_to_draft';
export const AGENTS_UPLOAD_POLICY: string = 'upload_policy';
export const AGENTS_DUPLICATE_AGENT: string = 'duplicate_agent';
export const AGENTS_UNLOCK_AGENT: string = 'unlock_agent';
export const AGENTS_GET_TEST_RESULTS: string = 'test_results';
export const AGENTS_GET_TEST_SUITE_RUNS: string = 'test_suite_runs';
export const AGENTS_GET_TEST_SUITE_RUN_DETAIL: string = 'test_suite_run_detail';
export const AGENTS_GET_TEST_CASES: string = 'test_cases';
export const AGENTS_RUN_TESTS: string = 'run_tests';
export const AGENTS_STOP_TESTS: string = 'stop_tests';
export const AGENTS_ADD_TEST_CASE: string = 'add_test_case';
export const AGENTS_UPDATE_TEST_CASE: string = 'update_test_case';
export const AGENTS_PUBLISH_TEST_CASE: string = 'publish_test_case';
export const AGENTS_DELETE_TEST_CASE: string = 'delete_test_case';
export const AGENTS_COPY_TEST_CASES: string = 'copy_test_cases';
export const AGENTS_DELETE_TEST_RESULTS: string = 'delete_test_results';
export const AGENTS_GET_ROOM_ID: string = 'get_room_id';
export const AGENTS_GET_STT_LANGUAGE_SUPPORT: string = 'voice-config/stt-language-support';
export const AGENTS_GET_MOBILE_NUMBERS: string = 'get_mobile_numbers';
export const AGENTS_CREATE_MOBILE_NUMBER: string = 'create_mobile_number';
export const AGENTS_UPDATE_MOBILE_NUMBER: string = 'update_mobile_number';
export const AGENTS_DELETE_MOBILE_NUMBER: string = 'delete_mobile_number';
export const AGENTS_GET_AVAILABLE_MOBILE_NUMBERS: string = 'get_available_mobile_numbers';
export const AGENTS_DELETE_DOCUMENT: string = 'delete_document';
export const AGENTS_RUN_ACTION: string = 'run';
export const AGENTS_GET_EXPERIMENTS: string = 'get_experiments';
export const AGENTS_CREATE_OR_UPDATE_EXPERIMENT: string = 'create_or_update_experiment';
export const AGENTS_DELETE_EXPERIMENT: string = 'delete_experiment';
export const AGENTS_RUN_CODE_BLOCK: string = 'run_code_block';
export const AGENTS_GENERATE_COMMIT_MESSAGE: string = 'generate_commit_message';
export const AGENTS_ADD_APPROVAL: string = 'add_approval';
export const AGENTS_REMOVE_APPROVAL: string = 'remove_approval';
export const AGENTS_REQUEST_APPROVAL: string = 'request_approval';
export const AGENTS_RESET_APPROVALS: string = 'reset_approvals';
export const AGENTS_GENERATE_TEST_CASES: string = 'generate_test_cases';
export const AGENTS_CREATE_TEST_CASE: string = 'create_test_case';
export const AGENTS_GET_CHANGE_LOGS: string = 'get_change_logs';
export const AGENTS_ADD_CHANGE_LOG: string = 'add_change_log';

// Shared Code (Code Blocks) endpoints
export const AGENTS_SHARED_CODE_CREATE_TEMPLATE: string = 'shared_code/create_template';
export const AGENTS_SHARED_CODE_CREATE_VERSION: string = 'shared_code/create_version';
export const AGENTS_SHARED_CODE_PUBLISH_VERSION: string = 'shared_code/publish_version';
export const AGENTS_SHARED_CODE_LIST_TEMPLATES: string = 'shared_code/list_templates';
export const AGENTS_SHARED_CODE_LIST_VERSIONS: string = 'shared_code/list_versions';
export const AGENTS_SHARED_CODE_GET_TEMPLATE: string = 'shared_code/get_template';
export const AGENTS_SHARED_CODE_UPDATE_VERSION: string = 'shared_code/update_version';

// Agent ↔ Shared Code linking (post-conversation)
export const AGENTS_ATTACH_POST_CONVERSATION_REF: string = 'attach_post_conversation_ref';
export const AGENTS_DETACH_POST_CONVERSATION_REF: string = 'detach_post_conversation_ref';
export const AGENTS_PULL_LATEST_POST_CONVERSATION: string = 'pull_latest_post_conversation';
// Agent ↔ Shared Code linking (executable blocks)
export const AGENTS_ATTACH_EXECUTABLE_BLOCK_REF: string = 'attach_executable_block_ref';
export const AGENTS_DETACH_EXECUTABLE_BLOCK_REF: string = 'detach_executable_block_ref';
export const AGENTS_PULL_LATEST_EXECUTABLE_BLOCK: string = 'pull_latest_executable_block';

// Shared policies
export const AGENTS_SHARED_POLICIES_LIST: string = 'shared_policies/list';
export const AGENTS_SHARED_POLICIES_ATTACH: string = 'shared_policies/attach';
export const AGENTS_SHARED_POLICIES_DETACH: string = 'shared_policies/detach';
export const AGENTS_SHARED_POLICIES_TEMPLATES_LIST: string = 'shared_policies/template_list';
export const AGENTS_SHARED_POLICIES_TEMPLATES_CREATE: string = 'shared_policies/create';
export const AGENTS_SHARED_POLICIES_TEMPLATES_UPDATE: string = 'shared_policies/update';
export const AGENTS_SHARED_POLICIES_TEMPLATES_PUBLISH: string = 'shared_policies/publish';
export const AGENTS_SHARED_POLICIES_TEMPLATES_VERSIONS: string = 'shared_policies/versions';
export const AGENTS_SHARED_POLICIES_TEMPLATES_DELETE: string = 'shared_policies/delete';
export const AGENTS_SHARED_POLICIES_VERSION_UPDATE_INTERNAL: string =
  'shared_policies/version/edit';
