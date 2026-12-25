"""The shared cases R33 slice S3 retagged with `diagnostic_locations` (issue #1279).

Requirement inventories written before S3 compare `requires` without that tag, but only for
these 70 cases, listed here rather than read from the C++ gap file: a case tagged later must
update its inventory, even if it is also added to the gap list.
"""

from __future__ import annotations

S3_RETAGGED = frozenset({
    "collect-validated-wrong-arity-two",
    "collect-validated-wrong-arity-zero",
    "count-as-pipe-stage-type-error",
    "diagnostic-error-wrong-arity",
    "diagnostic-field-wrong-arity",
    "diagnostic-reason-wrong-arity",
    "diagnostic-skipped-wrong-arity",
    "error-eval-undefined-name",
    "error-lambda-pattern-miss",
    "error-pattern-guard-all-fail",
    "error-pattern-miss",
    "error-pipeline-map-literal-stage",
    "error-pipeline-stage-undefined-name",
    "error-pipeline-stage-undefined-name-in-argument",
    "error-r20-no-matching-case",
    "error-r20-use-dotted-from-not-rename",
    "error-undefined-name",
    "error_runtime",
    "f2-module-cannot-read-entry-binding",
    "first-on-flow-type-error",
    "flow-collect-bare-stdin-hint",
    "flow-collect-non-seq-value-error",
    "flow-downstream-reuse-error",
    "flow-error-propagation-sum-on-flow",
    "flow-keep-some-err-raises",
    "flow-keep-some-non-flow-error",
    "flow-keep-some-stage-err-raises",
    "flow-single-use-error",
    "flow-take-single-use-error",
    "issue-306-seq-boundary-bool-collect-error",
    "issue-306-seq-boundary-map-collect-error",
    "issue-306-seq-boundary-string-collect-error",
    "issue-306-seq-boundary-string-each-error",
    "issue-306-seq-boundary-string-map-error",
    "issue-306-seq-boundary-string-run-error",
    "model-b-b-failed-initializer-leaves-name-unbound",
    "model-b-c-d8-terminal-grouped-miss",
    "model-b-c-disp-case-miss-identity",
    "model-b-c-disp-case-miss-pattern-group",
    "model-b-c-disp-no-matching-function",
    "model-b-c-disp-no-matching-function-new-group",
    "model-b-c-hdr-block-prefix-miss",
    "model-b-c-hdr-guard-error",
    "model-b-c-main-explicit-call-miss",
    "model-b-c-open-call-before-later-clause",
    "model-b-c-pat-fixed-miss-no-varargs-fallthrough",
    "model-b-link-some-admits-none",
    "model-b-link-unselected-contribution",
    "pipe_mode_bare_contains_guidance",
    "pipe_mode_bare_parse_int_error",
    "pipe_mode_sum_error",
    "pipe_mode_undefined_name_stage",
    "r29-records-arity-0",
    "r29-records-arity-2",
    "r30-map2-arity",
    "r31-sort-rows-arity-two-rows",
    "reduce-nonseq-int-error",
    "seq-compatible-collect-nonseq-error",
    "seq-compatible-drop-nonseq-error",
    "seq-compatible-each-nonseq-error",
    "seq-compatible-filter-nonseq-error",
    "seq-compatible-map-nonseq-error",
    "seq-compatible-run-nonseq-error",
    "seq-compatible-scan-nonseq-error",
    "seq-compatible-take-nonseq-error",
    "tail-stage-deep-loop",
    "tail-stage-innermost-wins",
    "tail-stage-last-of-two",
    "tail-stage-named-function",
    "tail-stage-plain-tail-call",
})


def requires_before_s3(name: str, requires) -> tuple[str, ...]:
    """`requires` without S3's tag when `name` is a retagged S3 case; unchanged otherwise."""
    if name not in S3_RETAGGED:
        return tuple(requires)
    return tuple(item for item in requires if item != "diagnostic_locations")
