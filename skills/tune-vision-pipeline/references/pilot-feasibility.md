# Qualify the pilot and size the budget

Load before funding the first search or making a deployment claim. A source-only inventory, baseline inspection, and development diagnosis can proceed with gaps recorded.

## Count eligible source groups

1. Inventory the recordings with available media, stable source and timeline identities, permitted use, and labels for the proposed outcome. Count distinct physical matches or capture sessions, independent groups, reviewed opportunities and verified negative coverage per split and format. Keep clips, camera angles, replays, alternate encodes and derived labels from one recording together. Group further when dependence between recordings would also affect the intended claim.
2. Separate development for diagnosis and search, validation for selecting and freezing the challenger, and sealed confirmation. Record disclosed or previously tuned recordings as development or regression evidence. Distinguish publisher annotations, draft or model-generated labels, and independently reviewed ground truth. A tally of all files or all anchors overstates usable sample support. Report unknown availability as unknown.
3. Check that the proposed metric, precision/coverage floor, priority slices and minimum worthwhile gain can be assessed with those groups. For sparse cohorts, record the supported diagnostic scope and the additional groups or reviews needed. Protect the sealed manifest and expose only its approved identity and adequacy to the planner.

## Time the same baseline twice

When execution is authorized, run one pinned baseline on one representative development workload in both **trace** and **lean** modes. Use the same source, config, model, runner, hardware, workload, and controlled cache and warm-up conditions. Record each run ID, duration, processed frames, output/drop comparison and trace overhead. Include input duration, scope, profile, repeats, and what the timing includes, such as decode, startup, I/O, scoring and export. Repeat under representative conditions before treating timing as a release gate or a reliable trial-cost range.

Name the intended deployment device and workload. If timing comes from an experiment server only, name the measured hardware/backend and label that cost **server-only**. Keep wall-clock trial cost separate from live end-to-end tail latency, throughput, drops, and memory. A replay, a trace run, and a real target workload may have different cost profiles.

Size the trial budget from measured cost at the planned fidelity and cache boundary. Reserve time for the incumbent, full-fidelity finalist, and any needed verification. If that cost is unknown, authorize only the targeted measurement or evidence-gathering scope already approved. Leave trial counts and timing claims provisional.

**Output.** Record `feasibility.json` when supported, or a structured summary with cohort/split revision, group counts and eligibility by format, baseline and timing references, trace and lean durations or missing reasons, execution hardware, deployment target or server-only scope, budget basis, and which phases have sufficient evidence. Never fill in a measurement or a label count from an unverified assumption.

[Grouped validation](https://www.biom.uni-freiburg.de/mitarbeiter/dormann/roberts-et-al-2017-ecography.pdf/at_download/file) · [NVIDIA performance measurement guidance](https://docs.nvidia.com/deeplearning/tensorrt/latest/performance/benchmarking.html)
