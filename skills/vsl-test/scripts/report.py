"""Export aggregate results only. Test output may contain secrets or paths."""
import json
from pathlib import Path
import re
from xml.etree import ElementTree

from checklist import checklist


def counts(output, xml=None):
    if xml is not None:
        if not xml.exists():
            return {}
        cases = ElementTree.parse(xml).findall('.//testcase')
        failed = sum(c.find('error') is not None or c.find('failure') is not None for c in cases)
        skipped = sum(c.find('skipped') is not None for c in cases)
        return dict(passed=len(cases) - failed - skipped, failed=failed, skipped=skipped)
    raw = {k: int(n) for k, n in re.findall(
        r'^(?:ℹ|#) (pass|fail|cancelled|skipped|todo) (\d+)', output, re.M)}
    if 'pass' not in raw or 'fail' not in raw:
        return {}
    return dict(passed=raw['pass'], failed=raw['fail'] + raw.get('cancelled', 0),
                skipped=raw.get('skipped', 0) + raw.get('todo', 0))


def markdown(data):
    totals = [sum(j.get(key, 0) for j in data['jobs']) for key in ('passed', 'failed', 'skipped')]
    lines = ['# Kết quả kiểm thử VSL Connect', '',
             f"Thời điểm {data['date']} · Nhóm `{data['suite']}` · Git `{data['git']}`",
             '', data['environment'], '',
             f'**{totals[0]} đạt · {totals[1]} lỗi · {totals[2]} bỏ qua** trong các nhóm đếm được số ca.',
             '',
             '| Nhóm | Trạng thái | Đạt | Lỗi | Bỏ qua | Giây |',
             '|---|---|---:|---:|---:|---:|']
    for job in data['jobs']:
        lines.append('| ' + ' | '.join(str(job.get(k, '—')) for k in
                     ('task', 'status', 'passed', 'failed', 'skipped', 'seconds')) + ' |')
    lines += ['', 'Số đếm lấy từ Node và pytest. Build được ghi riêng. Các ca trong danh mục '
              'nghiệp vụ cần đối chiếu từng tiêu chí trước khi đánh dấu đạt.', '']
    if 'browser' in data:
        lines += ['## Trình duyệt', '', data['browser'], '']
    if 'timings' in data:
        lines += ['## Phản hồi API', '',
                  'FastAPI TestClient và SQLite tạm. Mỗi route có một lần làm nóng, sau đó đo '
                  'tuần tự theo mili giây. Phân vị dùng thứ hạng gần nhất. Chưa đo tải đồng thời.', '',
                  '| GET | Mẫu | p50 | p95 | Cao nhất |', '|---|---:|---:|---:|---:|']
        for route, row in data['timings'].items():
            lines.append(f"| `{route}` | {row['n']} | {row['p50_ms']} | {row['p95_ms']} | {row['max_ms']} |")
    lines += ['', '## Nhận diện ký hiệu', '']
    if 'ai' in data:
        ai = data['ai']
        lines += [f"{ai['correct']}/{ai['n']} đúng, {ai['rejected']} từ chối. "
                  f"Accuracy {ai['accuracy']:.2%}, macro F1 {ai['macro_f1']:.3f}, p95 {ai['p95_ms']} ms.",
                  '', '| ID nhãn | Mẫu | Precision | Recall | F1 |', '|---|---:|---:|---:|---:|']
        for label, row in ai['per_class'].items():
            lines.append(f"| {label} | {row['n']} | {row['precision']:.3f} | {row['recall']:.3f} | {row['f1']:.3f} |")
        lines += ['', 'Ma trận nhầm lẫn theo nhãn thực → dự đoán nằm trong JSON đi kèm.']
    else:
        lines += ['Chưa có kết quả đánh giá trên tập độc lập có nhãn trong lần chạy này.']
    lines += ['', '## Giới hạn', '', 'Chưa xác minh cuộc gọi thật qua TURN, thiết bị di động thật, '
              'MySQL/TiDB, dịch vụ ngoài hay nghiệm thu với người dùng trong quy trình tự động này.']
    if data['warnings']:
        lines += ['', '## Lưu ý', ''] + ['- ' + w for w in data['warnings']]
    lines += ['', '## Chạy lại', '', '```text', data['command'], '```', '']
    return '\n'.join(lines)


def save(directory, data, temp):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    stem = directory / ('vsl-' + data['suite'] + '-' + re.sub(r'\D', '', data['date'])[:14])
    files = [('.md', markdown(data)), ('.json', json.dumps(data, ensure_ascii=False, indent=2))]
    if data['suite'] == 'full':
        files.append(('.cases.md', checklist(temp)))
    for suffix, content in files:
        with stem.with_suffix(suffix).open('x', encoding='utf8') as dest:
            dest.write(content)
        print(stem.with_suffix(suffix))
