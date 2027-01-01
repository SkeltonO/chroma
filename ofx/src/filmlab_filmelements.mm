#include "element_frame.h"

namespace filmlab_filmelements {
void applyFilmElements(FEFrame &frame,const FilmElementsSettings &s,int frameIndex) {
    if (!s.identity())
        filmlab::applyElements(frame.pixels,frame.width,frame.height,
                               filmlab::prepareElements(s,frameIndex,24.0));
}
}
