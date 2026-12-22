#pragma once
namespace filmlab_presets {
inline std::string basePath(OfxParamSetHandle set) {
    OfxParamHandle handle=nullptr;
    if (gParam->paramGetHandle(set,"filmPresetFile",&handle,nullptr)!=kOfxStatOK) return {};
    char *raw=nullptr;
    if (!handle || gParam->paramGetValue(handle,&raw)!=kOfxStatOK || !raw) return {};
    std::string file(raw);
    for (const std::string ext : {".flpreset",".cube"}) {
        if (file.size()>=ext.size() && file.compare(file.size()-ext.size(),ext.size(),ext)==0) {
            file.resize(file.size()-ext.size());
            break;
        }
    }
    return file;
}
inline std::string path(OfxParamSetHandle set) {
    auto file=basePath(set);
    return file.empty() ? file : file+".flpreset";
}
}
