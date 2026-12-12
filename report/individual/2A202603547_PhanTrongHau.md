# Báo cáo cá nhân · Day26 Release gate — PhanTrongHau-2A202603547

> Mọi lần chạy CP2–CP5 và bonus đều gửi trace lên Langfuse (`jp.cloud.langfuse.com`); `trace_id` của từng ticket nằm trong `items[].trace_id` của report JSON.

## 1. Thông tin

- Họ tên: Phan Trọng Hậu
- MSSV (trùng `student.yaml`): 2A202603547
- Email: phantronghau.dev@gmail.com
- Link repository: https://github.com/Phan-Trong-Hau/K5-Track2-DAY26-PhanTrongHau-2A202603547-LLMOps-AgentOps-Release-Observability
- Dataset version: `ds-a16223d271` (main), `ds-6d54f7115a` (peak)
- Hệ điều hành / Python: Linux / Python 3.12.3

## 2. CP1 — Trace agent ADK

- Code TODO 2–7 đã làm trong `src/part1_adk_tracing.py`: `GoogleADKInstrumentor().instrument()`; `hello_agent` có instruction bắt gọi `say_hello` và `tools=[say_hello]`; Example 2 dùng `propagate_attributes(trace_name="hello-agent-request", tags=["google-adk","cookbook"], metadata={"example":"named-trace"})`; pipeline `researcher` lưu `output_key="research_notes"`, `writer` đọc `{research_notes}`, `edges=[("START", researcher, writer)]`; Example 4 tạo trước `Langfuse.create_trace_id()` và gửi `create_score(name="user-feedback", value=1, data_type="NUMERIC", comment="The answer was helpful.")`.
- Đã chạy với `GEMINI_MODEL=gemini-3.5-flash-lite` (log: `submission/evidence/cp1-run.log`). Trace Example 4 `adk-request` có score `user-feedback`: `69f939cbc0c3d911186e135dbe0bfc60`. Trace Example 1 (span `call_llm` → tool `say_hello` → `call_llm`): `9c4cbad7ed2d8b60052119a10d7714d3` (`cp1-trace-example1.png`). `hello-agent-request` (tag `google-adk`, `cookbook`): `9f4653467cabf919a1a91f8318d7cacc` (`cp1-trace-named.png`, metadata `example = named-trace`: `cp1-trace-named-metadata.png`). `research-pipeline` (span `agent_run [researcher]` + `agent_run [writer]`, tag `multi-agent`, 227 tokens): `78e3a8ee0b673a20bb2ba396c72a9536` (`cp1-trace-pipeline.png`). `adk-request` có score `user-feedback: 1.00`: `cp1-trace-score.png`.
- Vì sao Example 2 phải dùng `run_async()`: `propagate_attributes` đặt tên/tag/metadata vào OpenTelemetry context hiện tại (contextvars). `runner.run()` là wrapper đồng bộ chạy event loop của agent ở một thread riêng, nên context của thread gọi không được truyền vào; các span ADK sinh ra ở thread kia không nhận attributes. `run_async()` chạy trong cùng task/context nên mọi span con kế thừa được attributes.

## 3. CP2 — Release unit và baseline

- Digest của v1: `sha256:417e8368e80dc27a`
- Trường trong digest: `model`, `params`, `prompt`, `tools` (PINNED_FIELDS) — đây là những thứ quyết định hành vi. `name`, `description`, `commit_message` chỉ mô tả, không đổi output nên không làm đổi digest. Digest được tính trên JSON `sort_keys=True` nên không phụ thuộc thứ tự key (kể cả key lồng).
- Metric baseline v1 (`submission/reports/eval-v1-417e8368.json`): score 63.3% [category 80.0%, priority 40.0%, escalate 70.0%], json_valid 95.0%, tool_error 0.0%, p95 1057 ms, cost $0.000065/item.
- Field yếu nhất: **priority (40%)**. Ví dụ trong report v1: `T002` (sai_dia_chi, model trả `P3` – sai priority, đơn bị giữ ở kho), `T003` (giao_tre, trả `P3` – sai priority), thêm `T007`, `T012`. Trace (report v1): T002 `792fb1eba25d7806ef5efc271076a514`, T003 `576fde7b504cb4d85488bf6484e1768a`, T007 `9be44e56a8ffbc993f8266311e4397d7`. Nguyên nhân: prompt v1 chỉ nói "priority là P1, P2 hoặc P3" mà không có luật khi nào là P1/P2/P3. Ảnh: lọc Version `v1-417e8368` (`cp2-langfuse-filter-v1.png`), trace T002 output `P3` (`cp2-trace-v1-T002.png`), tổng quan `cp2-langfuse-traces.png`.
- Sửa `v1.yaml` sau khi đăng ký: `release`/`eval --label production` so digest file với digest trong registry, lệch thì dừng với thông báo "đã bị sửa sau khi đăng ký (digest khác)". Đúng như vậy vì version phải bất biến: nếu file đổi mà version giữ nguyên thì "production = v1" không còn định danh chính xác thứ đang chạy và rollback về v1 sẽ không khôi phục đúng hành vi cũ. Thay đổi phải thành bundle mới → version mới.

## 4. CP3 — Eval gate

- INCONCLUSIVE (`submission/evidence/cp3-gate-inconclusive.txt`): `gate --baseline eval-v1-417e8368.json --candidate eval-v1-limit10.json` → **INCONCLUSIVE**, exit 2, lý do `candidate: n=10 < min_samples=15`. Đáng chú ý: candidate 10 ticket có json_valid 100% và score bằng baseline (63.3%) — nhìn số thì "đẹp" nhưng không đủ mẫu.
- Bundle `scratch/v1-temp.yaml` (v1 với temperature 0.2 → 0.9, `cp3-gate-scratch.txt`): **FAIL**, exit 1. score 63.3% → 53.3% (priority 40% → 25%, category 80% → 75%, escalate 70% → 60%); `score_drop = 0.10 > 0.02`. 4 check còn lại đạt (json 0.95, tool_err 0, latency ratio 1.0, cost ratio 1.0) — temperature không đổi cost/latency mà chỉ giảm độ đúng.
- INCONCLUSIVE ≠ FAIL: FAIL nghĩa là đủ bằng chứng và bằng chứng cho thấy bản này tệ; INCONCLUSIVE nghĩa là chưa biết. Không được coi là PASS vì với n=10 (hoặc judge chưa chấm đủ) metric có phương sai lớn — chính ví dụ trên cho json_valid 100% trên 10 mẫu trong khi trên 20 mẫu là 95%. Cho qua khi thiếu bằng chứng là cách chất lượng tụt "âm thầm" như sự cố 23h.
- `score_drop` so với baseline: ngưỡng tuyệt đối không biết production hiện tốt tới đâu. Với v2 đang ở 88.3%, hotfix v3 tụt còn 66.7% vẫn có thể trên một ngưỡng tuyệt đối kiểu 60%; so tương đối bắt được "tụt vài điểm nhưng vẫn trên ngưỡng".

## 5. CP4 — Candidate và phát hành

- `v2.yaml` (`sha256:159c9337ec0a50c8`) nhắm vào priority: thêm luật `P1:/P2:/P3:` rõ ràng; ngoài ra thêm định nghĩa từng category, luật escalate ("Đặt escalate = true khi …") và một ví dụ. Giữ `logix-mini`, temperature 0.2, max_tokens 256, tool schema giữ nguyên `order_id`.

| Metric | v1 | v2 |
|---|---|---|
| score | 63.3% | 88.3% |
| category / priority / escalate | 80.0% / 40.0% / 70.0% | 90.0% / 90.0% / 85.0% |
| json_valid / tool_error | 95.0% / 0% | 95.0% / 0% |
| p95 latency | 1057 ms | 1126 ms |
| cost / item | $0.000065 | $0.000091 |

- Đánh đổi: prompt dài hơn → cost ×1.40 (giới hạn 2.0) và p95 ×1.065 (giới hạn 1.3). Còn dư địa cả hai; priority tăng +50 điểm.
- Release `paused`: `rel-75974a7e70` (`--judge-timeout 0.3` → judge_coverage 0.7 < 0.9 → INCONCLUSIVE, production vẫn v1). Release `promoted`: `rel-7d7d947f11` (PASS, production → v2). Evidence: `submission/reports/rel-<id>-{baseline,candidate,gate}.json`.
- Link PR check `eval-gate` xanh: https://github.com/Phan-Trong-Hau/K5-Track2-DAY26-PhanTrongHau-2A202603547-LLMOps-AgentOps-Release-Observability/pull/1 (base `ci-base-v1` có production = v1, vì v2 đã được promote trên `main`). Không merge vì `main` đã có v2. Run `eval-gate` trên nhánh PR: https://github.com/Phan-Trong-Hau/K5-Track2-DAY26-PhanTrongHau-2A202603547-LLMOps-AgentOps-Release-Observability/actions/runs/48949792083 (success, PASS). Check trên PR #1: https://github.com/Phan-Trong-Hau/K5-Track2-DAY26-PhanTrongHau-2A202603547-LLMOps-AgentOps-Release-Observability/actions/runs/48950509567 (pass). Ảnh: `submission/evidence/cp4-pr-green.png`, `submission/evidence/cp4-cp5-pr-checks.png`.
- So trace v1/v2 cùng ticket: `T003` — v1 trả `P3` (sai), v2 trả đúng priority. Trace: v1 `8a7f48ce5ca73ff81f4590d88f27396c` vs v2 `0d9dc599f2fcc80e080da53c46968d2a` (release `rel-7d7d947f11`). Ticket T003 (khách VIP trễ 5 ngày): v1 trả `P3`, field_accuracy 0.67; v2 trả `P1`, field_accuracy 1.00. Ảnh: `cp4-trace-v1-T003.png`, `cp4-trace-v2-T003.png`.

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (UTC, 2026-12-12):
  - 07:53:20 `make-fault` sinh `v3-hotfix.yaml` ("Câu trả lời tự nhiên, bớt máy móc cho đội CSKH").
  - 07:53:24 `rel-eae5f710d0` gate **FAIL** → **blocked**, production giữ v2.
  - 07:53:29 `rel-aa59d1428e` **override-promoted** (`emergency-promotion-v1`, ticket INC-2612) → production v3.
  - Ngay sau đó `eval --label production` → score 66.7% (`eval-v3-hotfix-5d4649c3.json`) — regression xác nhận.
  - 07:53:32 `rel-cda3d44838` **rolled-back** → production v2.
- **Thay đổi** (`submission/evidence/cp5-diff.txt`): chỉ `params` đổi: `temperature 0.2 → 1.0`. Prompt, model, tools giữ nguyên.
- **Nguyên nhân gốc**: temperature 1.0 làm output phân loại ngẫu nhiên hơn. Gate: score 88.3% → 66.7%, `score_drop = 0.2167 > 0.02`; priority 90% → 50%, category 90% → 80%, escalate 85% → 70%. Các check khác OK (json 0.95, latency/cost ratio 1.0) → lỗi không gây crash hay chậm, chỉ giảm chất lượng ("im lặng"). Ticket minh họa (so baseline/candidate của `rel-eae5f710d0`): `T003` priority đúng → `P3` sai; `T014` cả 3 field đúng → `khac/P3` sai cả category, priority, escalate; `T033` escalate đúng → sai. Trace (lọc version `cand-5d4649c3`, release `rel-eae5f710d0`): T003 `c37799c81c1cacd4dbad004726f4fd77`, T014 `3d10332148f18b91c38d33c9836364b8`, T033 `7140fbc030dc36bde79a84e1a5b6ff9f`; so với v2 cùng release: T003 `95ae80cc4ef3ff8f79d59f1baa890df5`. Ảnh: `cp5-trace-hotfix-1.png` (T003 VIP trễ 5 ngày → `P3`, field_accuracy 0.67), `cp5-trace-hotfix-2.png` (T014 khách VIP chờ hoàn 1.200.000đ → `khac/P3`, field_accuracy 0.00).
- **Nếu chỉ có ngưỡng tuyệt đối** (json_valid ≥ 0.95, tool_error ≤ 0.05): v3 có json_valid 0.95 và tool_error 0 → **lọt qua**. Chỉ `score_drop` so với baseline bắt được.
- **Override**: reason "Sales yêu cầu lên hotfix CSKH trong tối nay dù gate FAIL", ticket INC-2612. Nên kiểm soát: chỉ các override có tên trong policy; bắt buộc reason + ticket (đã enforce); cần người duyệt thứ hai khác actor; giới hạn thời gian (tự rollback nếu không có xác nhận); bắt buộc chạy eval production ngay sau override và cảnh báo.
- **Rollback**: `python src/run.py rollback --to-version 2 --reason "..." --ticket INC-2612`, mất **≈1 s** (gồm khởi động Python và mirror nhãn lên Langfuse) (`cp5-rollback.txt`). Chỉ dời nhãn `production` về version bất biến đã có digest — không build, không deploy lại, không chạy eval; khác rollback code phải revert, build, CI, deploy.
- **Phòng ngừa**: PR đổi bundle bắt buộc qua gate (branch protection với check `eval-gate`); review riêng các thay đổi `params`; override cần 2 người duyệt; canary (B1) trước khi 100%.
- Link PR check `eval-gate` đỏ: https://github.com/Phan-Trong-Hau/K5-Track2-DAY26-PhanTrongHau-2A202603547-LLMOps-AgentOps-Release-Observability/pull/2 (base `ci-base-v2`, production = v2). Không merge. Run `eval-gate` trên nhánh PR: https://github.com/Phan-Trong-Hau/K5-Track2-DAY26-PhanTrongHau-2A202603547-LLMOps-AgentOps-Release-Observability/actions/runs/48950095943 (failure: score_drop 0.2167 > 0.02). Check trên PR #2: https://github.com/Phan-Trong-Hau/K5-Track2-DAY26-PhanTrongHau-2A202603547-LLMOps-AgentOps-Release-Observability/actions/runs/48950514794 (fail). Ảnh: `submission/evidence/cp5-pr-red.png`, `submission/evidence/cp4-cp5-pr-checks.png`.

## 7. Bonus

- **B1 — Canary** (`tests/test_my_canary.py`, 5 test): tăng 5% → 25% → 50% không đổi cohort session đang mở; giảm tỉ lệ cũng không đổi; session mới theo đúng tỉ lệ (~25%); `abort` trả danh sách canary đã sort, session mới về stable, session cũ giữ cohort tới khi drain; `end_session` giải phóng assignment. Test đầu sẽ fail nếu `assign` bốc thăm lại mỗi lượt. Hash ổn định chưa đủ vì so `bucket < percent` với **tỉ lệ hiện tại**: session có bucket 12 là stable ở 5% nhưng thành canary khi lên 25% — đổi bundle giữa ticket. Phải lưu cohort lần đầu.
- **B2 — Drift** (`b2-drift.txt`): PSI = **0.8259 → drift** (giao_tre 25% → 57.5%, hang_hong 30% → 5%). Cùng bundle v2, eval trên peak (`b2-eval-peak.txt`, report `eval-v2-peak.json`): score 88.3% → 93.3% (category 85%, priority 95%, escalate 100%), cost/latency gần như không đổi. Metric production đổi dù bundle không đổi — ở đây tăng vì mix đầu vào dễ hơn, nghĩa là so metric giữa các ngày mà không xét drift sẽ hiểu sai. Cảnh báo: PSI tính trên cửa sổ trượt đủ lớn (≥ 200 ticket/ngày), cảnh báo `watch` khi 0.1–0.2 và `drift` khi > 0.2 kéo dài ≥ 2 cửa sổ liên tiếp; chỉ page khi drift đi kèm metric chất lượng giảm, để tránh báo động giả vì mùa vụ.

## 8. Khó khăn và cách xử lý

- Gemini `gemini-3.5-flash` trả 503 (quá tải), `gemini-2.5-flash(-lite)` trả 404 (không còn cho user mới) → dùng `gemini-3.5-flash-lite`.
- `eval --bundle v1.yaml --limit 10` mặc định ghi đè `eval-v1-417e8368.json` (cùng tên file với baseline) → dùng `--out` để tách `eval-v1-limit10.json`, chạy lại baseline đầy đủ.

## 9. Tự đánh giá

- Tự chấm: C1 8/10 (thiếu ảnh trace), C2 14/15, C3 25/25, C4 16/20 (thiếu ảnh PR/trace), C5 16/20, C6 7/10; bonus B1 5, B2 5.
- Học được nhiều nhất: gate phải so với baseline và phân biệt "thiếu bằng chứng" với "xấu"; hotfix temperature của tôi giữ nguyên mọi ngưỡng tuyệt đối nhưng làm tụt 21.7 điểm.

## 10. Tài liệu tham khảo

- Slide Day26; Langfuse Cookbook "Observability for Google ADK".
- Công cụ AI: Claude Code — hỗ trợ cài TODO, viết test canary và nháp báo cáo; số liệu lấy từ report do CLI sinh ra.
