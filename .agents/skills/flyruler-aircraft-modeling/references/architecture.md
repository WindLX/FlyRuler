# Model responsibilities and GTM reference map

A module earns its place by owning a real responsibility. The minimal template deliberately has fewer modules than GTM.

| Responsibility | Location | Keep out |
| --- | --- | --- |
| Local equations and their configuration | components/<physics>.py | Whole-aircraft configuration, file/transport management |
| Aircraft selection and cross-component derivation | config.py | Component equations and runtime simulation state |
| Instances, connections, load summation and root exports | system.py | Initialization, trim, recording, servers and compiler policy |
| Semantic channel order and relocatable path names | layout.py | Cached SDK offsets/dimensions |
| Physical initial conditions, input packing and host observations | init.py | A second set of production dynamics |
| Resource decoding/validation | resources.py, when needed | Runtime MAT loading |
| Trim using production equations and std solvers | trim.py, when needed | Independent approximate trim equations |
| Protocol/control-device adapters | interface/, when needed | Networking inside physical Blocks |

Components consume their local configuration. Aircraft factories inject shared geometry explicitly; components do not import the aggregate config to retrieve a few fields. Use a System when a real composition varies, as GTM Engine selects a lag model and load model. Do not split every formula into a Block or add proxy/fanout Blocks.

Reuse std EOM, gravity, atmosphere, actuator, wind and engineering utilities. Make body force/moment sums visible in assembly. Distinguish actual algebraic feedback from state-derived feedback using the current compiler's dependency rules; do not insert delays merely to make a graph compile.

## Read GTM for a specific decision

- `models/fr_gtm/src/fr_gtm/components/aero.py`: local AeroConfig, validated resources and aerodynamic ownership.
- `components/engine.py`: configuration and actual lag/load subsystem composition.
- `config.py`: explicit full/subscale factories and shared geometry injection.
- `system.py`: assembly, frame transformations, load sums and deliberate root exports.
- `layout.py`: immutable semantic paths with independently relocatable instance and public I/O roots.
- `init.py`: validated host initialization versus backend-native reusable initialization; command packing and observation interpretation.
- `trim.py`: a production-model wrapper and std TrimSolver, not copied dynamics.
- `interface/`: optional stick/protocol dependencies separated from model use.
- `docs/dev/01-architecture.md`: the physical and ownership explanation behind that implementation.

GTM's 17 measurement channels, full/subscale factories, JetCat equations, degree-valued interfaces and gtm_ad reference adaptations are model-specific. Copy the responsibility pattern, not those choices. Evaluate default-object construction and resource loading against the new model's needs rather than treating every existing GTM implementation detail as a rule.
