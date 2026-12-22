#pragma once
#if defined(__APPLE__) && defined(FILMLAB_METAL)
#include <CoreFoundation/CoreFoundation.h>
#include <fstream>
#include <map>
#include <mutex>
#include <filesystem>
namespace liveStock {
struct Link {
    OfxParamSetHandle set;
    FilmStage stage;
    std::string dir;
    CFRunLoopTimerRef timer=nullptr;
    int last=0;
    bool busy=false;
};
static std::recursive_mutex lock;
static std::map<OfxImageEffectHandle,Link> links;
static void stop(OfxImageEffectHandle instance) {
    std::lock_guard<std::recursive_mutex> guard(lock);
    auto it=links.find(instance);
    if(it==links.end()) return;
    auto &l=it->second;
    if(l.timer) {CFRunLoopTimerInvalidate(l.timer); CFRelease(l.timer);}
    for(auto name:{"initial.json","closed","ack","update","update.tmp"}) unlink((l.dir+"/"+name).c_str());
    rmdir(l.dir.c_str());
    links.erase(it);
}
static void poll(CFRunLoopTimerRef timer,void *opaque) {
    auto instance=(OfxImageEffectHandle)opaque;
    std::lock_guard<std::recursive_mutex> guard(lock);
    auto it=links.find(instance);
    if(it==links.end() || it->second.timer!=timer || it->second.busy) return;
    auto link=it->second;
    try {
        std::string path=link.dir+"/update";
        if(access(path.c_str(),F_OK)==0 && std::filesystem::file_size(path)<32768) {
            std::ifstream in(path);
            in.imbue(std::locale::classic());
            int seq;
            std::string key,master,json;
            double exposure,power;
            filmlab::Params check{};
            if(in>>seq>>key && seq>link.last && std::getline(in>>std::ws,master) &&
               std::getline(in,json) && in>>exposure>>power && std::abs(exposure)<=4 &&
               std::abs(power)<=2 && readMasterCurves(master.c_str(),check) &&
               !json.empty() && json.front()=='{' && json.back()=='}') {
                int n=0;
                while(n<kStockCount && key!=kStockKeys[n]) ++n;
                if(n==kStockCount) return;
                it->second.busy=true;
                auto set=link.set;
                auto active=[&](){auto x=links.find(instance);return x!=links.end()&&x->second.timer==timer;};
                auto change=[&](const char *id,double v,bool choice) {
                    if(!active()) return false;
                    auto h=getParam(set,id);
                    if(!h) return true;
                    if(choice) return intOf(set,id,-1)==int(v)||gParam->paramSetValue(h,int(v))==kOfxStatOK;
                    return std::abs(valueOf(set,id,0)-v)<1e-6||gParam->paramSetValue(h,v)==kOfxStatOK;
                };
                const bool group=gParam->paramEditBegin && gParam->paramEditEnd &&
                    gParam->paramEditBegin(set,"FilmLab stock editor")==kOfxStatOK;
                bool ok=true;
                if(link.stage!=FilmStage::Print)
                    ok=change(P_NEG_STOCK,kStockMenus[n][0],true)&&change(P_EXPOSURE,exposure,false);
                if(ok && link.stage!=FilmStage::Negative)
                    ok=change(P_PRINT_STOCK,kStockMenus[n][1],true)&&change(P_PRPOWER,power,false);
                if(!active()) return;
                auto h=getParam(set,P_MASTER_CURVES);
                std::string value=master+"|"+json;
                if(ok && h) ok=gParam->paramSetValue(h,value.c_str())==kOfxStatOK;
                if(!active()) return;
                if(group) gParam->paramEditEnd(set);
                if(!active()) return;
                auto &current=links.at(instance);
                current.busy=false;
                current.last=seq;
                char *readback=nullptr;
                if(ok && h && gParam->paramGetValue(h,&readback)==kOfxStatOK && readback && value==readback)
                    std::ofstream(link.dir+"/ack")<<seq;
            }
        }
        if(!access((link.dir+"/closed").c_str(),F_OK)) stop(instance);
    } catch(...) {stop(instance);}
}
static std::string start(OfxImageEffectHandle instance,OfxParamSetHandle set,FilmStage stage,int choice) {
    std::lock_guard<std::recursive_mutex> guard(lock);
    stop(instance);
    auto path=(std::filesystem::temp_directory_path()/"FilmLab-live-XXXXXX").string();
    if(!mkdtemp(path.data())) return {};
    auto &l=links[instance];
    l={set,stage,path};
    std::string raw="{}";
    char *text=nullptr;
    auto h=getParam(set,P_MASTER_CURVES);
    if(h && gParam->paramGetValue(h,&text)==kOfxStatOK && text) {
        if(auto p=strchr(text,'|')) raw=p+1;
    }
    std::ofstream out(path+"/initial.json");
    out.imbue(std::locale::classic());
    out<<"{\"stock\":\""<<kStockKeys[choice]<<"\",\"curves\":"<<raw
       <<",\"exposure\":"<<(stage==FilmStage::Print?0:valueOf(set,P_EXPOSURE,0))
       <<",\"power\":"<<(stage==FilmStage::Negative?0:valueOf(set,P_PRPOWER,0))<<"}";
    out.close();
    CFRunLoopTimerContext ctx={0,instance,nullptr,nullptr,nullptr};
    l.timer=CFRunLoopTimerCreate(nullptr,CFAbsoluteTimeGetCurrent()+.1,.065,0,0,poll,&ctx);
    if(!l.timer||!out) {stop(instance);return {};}
    CFRunLoopAddTimer(CFRunLoopGetMain(),l.timer,kCFRunLoopCommonModes);
    return path;
}
}
#endif
