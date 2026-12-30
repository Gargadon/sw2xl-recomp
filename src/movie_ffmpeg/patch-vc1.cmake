# Writes a corrected copy of FFmpeg's vc1_pred.c. CMakeLists.txt includes it, with
# SW2_VC1_SOURCE and SW2_VC1_OUTPUT set. The file of the SDK does not change.
#
# In WMV9, a "direct" block of a B picture takes its vectors from the block at the
# same place of the next picture. The decoder of the console first moves back the
# vectors that point too far outside, in whole pixels. FFmpeg limits them after
# scaling them, so the blocks next to the borders showed another part of the picture.
file(READ "${SW2_VC1_SOURCE}" _text)
string(REPLACE "\r" "" _text "${_text}")
set(_function "void ff_vc1_pred_b_mv(VC1Context *v,")
set(_x "scale_mv(s->next_picture.motion_val[1][xy][0], v->bfraction")
set(_y "scale_mv(s->next_picture.motion_val[1][xy][1], v->bfraction")
foreach(_expected IN ITEMS "${_function}" "${_x}" "${_y}")
    string(FIND "${_text}" "${_expected}" _at)
    if(_at EQUAL -1)
        message(FATAL_ERROR "The movie patch does not match ${SW2_VC1_SOURCE}. Check the SDK version.")
    endif()
endforeach()
string(REPLACE "${_x}"
    "scale_mv(sw2_pull_back(v, s->next_picture.motion_val[1][xy][0], s->mb_x, s->mb_width), v->bfraction"
    _text "${_text}")
string(REPLACE "${_y}"
    "scale_mv(sw2_pull_back(v, s->next_picture.motion_val[1][xy][1], s->mb_y, s->mb_height), v->bfraction"
    _text "${_text}")
string(REPLACE "${_function}" [[
static int sw2_pull_back(const VC1Context *v, int mv, int mb, int count)
{
    const int position = mb * 8 + (mv >> 2);
    if (v->profile == PROFILE_ADVANCED)
        return mv;
    if (position < -8)
        return mv - 4 * (position + 8);
    if (position > count * 8)
        return mv - 4 * (position - count * 8);
    return mv;
}

void ff_vc1_pred_b_mv(VC1Context *v,]] _text "${_text}")
file(CONFIGURE OUTPUT "${SW2_VC1_OUTPUT}" CONTENT "@_text@" @ONLY NEWLINE_STYLE UNIX)
