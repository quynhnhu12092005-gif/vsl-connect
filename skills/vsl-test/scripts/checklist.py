"""Link selected acceptance criteria to exact passing pytest IDs, conservatively."""
from pathlib import Path
import re
from xml.etree import ElementTree

# Require every named test. A failed flow may have failed at a different step.
EVIDENCE = {
    'test_session_cookie_and_logout': 'SE-03',
    'test_csrf_is_bound_to_session_and_private_results_are_not_cached': 'SE-02 SE-06',
    'test_review_history_limit_validation_and_independent_owners': 'RV-11 RV-12 SE-07',
    'test_dictionary_literal_filters_and_query_boundaries': 'DI-05 DI-06',
    'test_video_type_and_size_limits[/predict/video]': 'SE-13',
    'test_video_type_and_size_limits[/video/predict]': 'SE-13',
    'test_admin_crud_requires_admin_session_and_csrf': 'AD-04 SE-01',
    'test_google_shared_domain_preserves_destination_and_requires_otp': 'SE-01',
    'test_shared_winter_appearance_requires_admin_to_change': 'AD-14',
    'test_admin_audit_logs_record_content_changes': 'AD-15',
    'test_google_change_needs_both_codes_and_no_early_mutation': 'AU-11',
    'test_edit_profile_validation_and_access': 'AU-09',
    'test_password_change_revokes_old_sessions': 'AU-02 SE-04',
    'test_avatar_requires_session_csrf_and_owner_access': 'SE-14',
    'test_public_content_and_pagination': 'LE-02',
    'test_guest_learning_and_account_owned_saves': 'LE-03',
    'test_explicit_url_has_priority_over_tidb': 'DB-03',
    'test_incomplete_tidb_does_not_silently_use_local_mysql': 'DB-04',
    'test_drop_sign_source_keeps_existing_dictionary_entry': 'DB-06',
    'test_unconfigured_database': 'DB-01',
    'test_six_member_capacity_idempotence_and_duplicate_tabs': 'RM-02',
    'test_private_admission_denial_applies_to_other_tabs': 'RM-08',
    'test_private_join_signaling_isolation_and_cascade': 'SE-15',
    'test_incoming_request_can_be_declined_and_outgoing_request_cancelled': 'FR-02',
    'test_room_invites_messages_review_links_and_blocking': 'FR-01 FR-03 FR-04',
    'test_gesture_prediction_accepts_only_the_configured_tensor_shape': 'AI-01',
    'test_browser[dictionary-desktop]': 'LE-02 DI-01 DI-02 DI-03 UI-06',
    'test_browser[dictionary-mobile]': 'UI-05 UI-06',
    'test_browser[learner]': 'LE-08 LE-09',
    'test_baseline': 'PF-01 PF-02 PF-03 PF-04',
}


def checklist(directory):
    passed = set()
    for job in ('pytest', 'performance', 'e2e'):
        path = directory / (job + '.xml')
        if path.exists():
            for test in ElementTree.parse(path).iter('testcase'):
                if not any(child.tag in ('error', 'failure', 'skipped') for child in test):
                    passed.add(test.attrib['name'])
    required = {}
    for name, ids in EVIDENCE.items():
        for key in ids.split():
            required.setdefault(key, set()).add(name)
    cases = {}
    for path in sorted((Path(__file__).resolve().parent.parent / 'references').glob('*.md')):
        for row in path.read_text(encoding='utf8').splitlines():
            if re.match(r'^\| [A-Z]{2}-\d{2} \|', row):
                key, action, expected = (cell.strip() for cell in row.strip('|').split('|'))
                if key in cases:
                    raise ValueError(f'Duplicate case {key}')
                cases[key] = (action, expected)
    if not required.keys() <= cases.keys():
        raise ValueError('Review references and case IDs')
    lines = []
    verified = 0
    for key, (action, expected) in sorted(cases.items()):
        names = required.get(key, set())
        ok = bool(names) and names <= passed
        verified += int(ok)
        state = 'Đạt' if ok else 'Cần đối chiếu'
        evidence = '<br>'.join(f'`{t}`' for t in sorted(names)) or '—'
        lines.append(f'| {key} | {action} | {expected} | {state} | {evidence} |')
    return '\n'.join(['# Đối chiếu ca kiểm thử VSL Connect', '',
        f'Có {verified}/{len(cases)} ca có đủ bằng chứng tự động theo bảng liên kết trong lần chạy này.',
        'Mỗi dòng là một tiêu chí nghiệp vụ. Một test có thể chứng minh nhiều tiêu chí và ngược lại. '
        'Chỉ tự đánh dấu đạt khi tất cả test pytest đã liên kết cùng đạt. “Cần đối chiếu” bao gồm '
        'ca chưa gắn test, chưa chạy hoặc cần xem lại. Xem lỗi và kết quả Node trong báo cáo cùng tên.',
        '', '| ID | Thao tác | Kỳ vọng | Trạng thái | Test liên kết |', '|---|---|---|---|---|',
        *lines, ''])
