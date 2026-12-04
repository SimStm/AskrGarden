// AskrGarden bark and wood: opaque, back-face culled, same wind.
shader_type spatial;
render_mode cull_back;

#define ASKR_BARK
#include "askr_vegetation_body.gdshaderinc"
