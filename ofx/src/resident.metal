// The horizontal pass reads the original immutable neighbourhood. The vertical
// pass reads only scratch and updates exactly one destination pixel per thread.
kernel void spatial(device packed_float3 *rgb [[buffer(0)]],
                    device packed_float3 *tmp [[buffer(1)]],
                    constant float *k [[buffer(2)]], constant int4 &cfg [[buffer(3)]],
                    constant float4 &a [[buffer(4)]], uint2 pos [[thread_position_in_grid]],
                    uint2 size [[threads_per_grid]]) {
    int r=cfg.x, op=cfg.y, channel=cfg.z;
    uint i=pos.y*size.x+pos.x;
    float3 sum=0;
    if (!cfg.w) {
        for(int t=-r;t<=r;++t) {
            float3 q=rgb[pos.y*size.x+clamp(int(pos.x)+t,0,int(size.x)-1)];
            if(op==1) q=max(q-a.w,0.f);
            if(op==2) q=float3(q.r*.2126f+q.g*.7152f+q.b*.0722f);
            sum+=q*k[t+r];
        }
        tmp[i]=sum;
    } else {
        for(int t=-r;t<=r;++t)
            sum+=float3(tmp[clamp(int(pos.y)+t,0,int(size.y)-1)*size.x+pos.x])*k[t+r];
        float3 q=rgb[i];
        if(op==0) q=q*(1.f-a.x)+sum*a.x;
        if(op==1) {
            if(channel<0) q+=sum*a.xyz;
            else q[channel]+=sum[channel]*a[channel];
        }
        if(op==2) {
            float l=q.r*.2126f+q.g*.7152f+q.b*.0722f;
            float d=l-sum.x;
            q*=clamp((l+a.x*d-a.y*d)/max(l,1.e-6f),0.f,4.f);
        }
        rgb[i]=q;
    }
}
kernel void projectFrame(device float *rgb [[buffer(0)]],constant Params &p [[buffer(1)]],
                         constant int &display [[buffer(2)]],device const float *saved [[buffer(3)]],uint i [[thread_position_in_grid]]) {
    float q[3]={rgb[3*i],rgb[3*i+1],rgb[3*i+2]};
    projectPixel(q,p);
    if(p.processingMode==0 && p.amount<1.f) {
        for(int c=0;c<3;++c) {
            float v=saved[3*i+c]*(1.f-p.amount)+q[c]*p.amount;
            q[c]=p.extendedOutput?v:clamp(v,0.f,1.f);
        }
    }
    if(display) linearToSrgb(q,q,3);
    for(int c=0;c<3;++c) rgb[3*i+c]=q[c];
}
kernel void elements(device const float *src [[buffer(0)]], device float *out [[buffer(1)]],
                     constant ElementFrame &e [[buffer(2)]],uint2 pos [[thread_position_in_grid]],
                     uint2 size [[threads_per_grid]]) {
    elementPixel(src,out,size.x,size.y,pos.x,pos.y,e);
}
