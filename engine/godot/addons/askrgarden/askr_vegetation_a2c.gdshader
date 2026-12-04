// AskrGarden leaves with alpha-to-coverage (needs MSAA in the project, otherwise it behaves like a plain cut).
shader_type spatial;
render_mode cull_disabled, alpha_to_coverage;

#define ASKR_A2C
#include "askr_vegetation_body.gdshaderinc"
