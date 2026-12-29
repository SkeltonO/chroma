#pragma once
// CPU reference and Metal source share scalar layout, sampling and seeded masks.
// BEGIN ELEMENT MATH
struct ElementFrame {
    float ca, direction, lens, edge, radius, vignette, border;
    float vigCentreX, vigCentreY, vigRadius, vigFeather, vigAspect;
    float zoom, tx, ty, cosine, sine, light;
    float spots, hair, size, opacity;
    float grainAmount, grainSize, grainDensity, grainCorr;
    int seed, grainSeed;
};

inline float feUnit(float x) { return x<0.f ? 0.f : x>1.f ? 1.f : x; }
inline float feSmooth(float x) { x=feUnit(x); return x*x*(3.f-2.f*x); }
inline float feSample(const float *src,int w,int h,float x,float y,int c) {
    x=x<0.f?0.f:x>float(w-1)?float(w-1):x;
    y=y<0.f?0.f:y>float(h-1)?float(h-1):y;
    int i=int(x),j=int(y),a=3*(j*w+i)+c;
    int b=i+1<w?a+3:a, nextRow=j+1<h?3*w:0;
    float u=x-i,v=y-j;
    return (src[a]*(1-u)+src[b]*u)*(1-v)+(src[a+nextRow]*(1-u)+src[b+nextRow]*u)*v;
}

// Each cell owns one bounded speck and one curved fibre. Centres stay
// inside the cell by more than their support, even at maximum size.
inline float feMask(float u,float v,const ElementFrame &e,int w,int h) {
    float aspect=float(w)/h;
    float x=u*18.f*aspect,y=v*18.f;
    int i=int(x),j=int(y);
    float m=0.f, aa=9.f/h;
    if(e.spots>0 && hash2(i,j,e.seed)<e.spots) {
        float dx=x-i-.2f-.6f*hash2(i,j,e.seed+1);
        float dy=y-j-.2f-.6f*hash2(i,j,e.seed+2);
        float r=e.size*(.009f+.025f*hash2(i,j,e.seed+3));
        m=feSmooth((r+aa-sqrtf(dx*dx+dy*dy))/(r*.48f+2*aa))*feUnit(r/aa);
    }
    if(e.hair>0 && hash2(i,j,e.seed+4)<e.hair) {
        float dx=x-i-.4f-.2f*hash2(i,j,e.seed+5);
        float dy=y-j-.4f-.2f*hash2(i,j,e.seed+6);
        float angle=6.2831853f*hash2(i,j,e.seed+7);
        float along=(dx*cosf(angle)+dy*sinf(angle))/(.095f*e.size);
        float crossAxis=dy*cosf(angle)-dx*sinf(angle)+.04f*along*along;
        float width=.006f*e.size;
        m+=feSmooth((width+aa-fabsf(crossAxis))/(2*aa))*feSmooth((1-fabsf(along))*5)*feUnit(width/aa);
    }
    return 1.f-e.opacity*feUnit(m);
}

inline void elementPixel(const float *src,float *out,int w,int h,int x,int y,const ElementFrame &e) {
    float fw=float(w),fh=float(h);
    float u=(x+.5f)/fw,v=(y+.5f)/fh;
    float nx=2*u-1,ny=2*v-1;
    // Reframe and gate weave map the output pixel to the film plane. Optical
    // effects and film-plane marks are evaluated there, with the lenses applied
    // last, so they move, crop and scale with the image instead of the frame.
    bool fixedImage=e.zoom==1.f && e.tx==0.f && e.ty==0.f &&
                    e.sine==0.f && e.cosine==1.f && e.lens==0.f;
    float dx=(nx*.5f-e.tx)*fw,dy=(ny*.5f-e.ty)*fh;
    float rx=(dx*e.cosine+dy*e.sine)/e.zoom;
    float ry=(dy*e.cosine-dx*e.sine)/e.zoom;
    float fnx=fixedImage?nx:(2.f*rx/fw),fny=fixedImage?ny:(2.f*ry/fh);
    // Radial coordinates normalised by half-diagonal: isotropic in pixel space,
    // corner-normalised to 1 at any aspect ratio (and identical to the
    // half-width/height metric on a square frame).
    float halfDiag=sqrtf(.5f*(fw*fw+fh*fh));
    float ax=fnx*fw/halfDiag,ay=fny*fh/halfDiag;
    float r2=.5f*(ax*ax+ay*ay);
    float lens=1.f+e.lens*r2;
    // FL_Vignette.dctl: scene-linear linear gain from smoothstep radius/feather
    // in normalised film-plane coordinates, with its own aspect and centre.
    float vu=(fnx*.5f+.5f-e.vigCentreX)/fmaxf(e.vigAspect,.01f);
    float vv=fny*.5f+.5f-e.vigCentreY;
    float vr=sqrtf(vu*vu+vv*vv);
    float vigEdge=feSmooth((vr-(e.vigRadius-.5f*e.vigFeather))/
                          fmaxf(e.vigFeather,1e-6f));
    float vigGain=1.f-e.vignette*vigEdge;
    float borderStops=e.border*feSmooth((fmaxf(fabsf(fnx),fabsf(fny))-.82f)/.18f);
    float gain=e.light*vigGain*exp2f(-borderStops);
    if(e.spots>0.f || e.hair>0.f)
        gain*=feMask(fnx*.5f+.5f,fny*.5f+.5f,e,w,h);
    float softness=e.edge*feSmooth((r2-.12f)/.65f);
    // FL_Grain.dctl companion: deterministic cell hash, channel correlation
    // corr/sqrt(1-corr^2), mid-tone envelope 4t(1-t), amplitude 0.06*AMOUNT.
    bool grained=e.grainAmount>0.f && e.grainDensity>=0.f && e.grainSize>0.f;
    float gm[3]={0.f,0.f,0.f};
    if(grained) {
        float cell=fmaxf(1.f,floor(e.grainSize/.8f+.5f));
        if(cell>4.f) cell=4.f;
        float gx=fixedImage?float(x):(fw-1.f)*.5f+rx;
        float gy=fixedImage?float(y):(fh-1.f)*.5f+ry;
        int cx=int(floor(gx/cell)),cy=int(floor(gy/cell));
        float ns=3.4641016f;
        float n0=(hash2(cx,cy,e.grainSeed)-.5f)*ns;
        float n1=(hash2(cx+7919,cy+104729,e.grainSeed)-.5f)*ns;
        float n2=(hash2(cx+15485863,cy+32452843,e.grainSeed)-.5f)*ns;
        float nc=(hash2(cx+49979687,cy+67867967,e.grainSeed)-.5f)*ns;
        float corr=e.grainCorr<0.f?0.f:e.grainCorr>1.f?1.f:e.grainCorr;
        float cw=sqrtf(fmaxf(1.f-corr*corr,0.f));
        gm[0]=corr*nc+cw*n0;gm[1]=corr*nc+cw*n1;gm[2]=corr*nc+cw*n2;
    }
    for(int c=0;c<3;++c) {
        float shift=(1-c)*e.ca*fw/3840.f;
        float px=(fixedImage?float(x):(fw-1.f)*.5f+lens*rx)+shift*(ax*r2+e.direction);
        float py=(fixedImage?float(y):(fh-1.f)*.5f+lens*ry)+shift*ay*r2;
        float value=feSample(src,w,h,px,py,c);
        if(softness>0.f) {
            float d=e.radius*fw/3840.f*lens;
            float sum=0;
            for(int j=-1;j<=1;++j) for(int i=-1;i<=1;++i)
                sum+=feSample(src,w,h,px+i*d,py+j*d,c)*float((i?1:2)*(j?1:2));
            value+=softness*(sum*.0625f-value);
        }
        float result=value*gain;
        if(grained) {
            float t=feUnit(result);
            float env=(1.f-e.grainDensity)+e.grainDensity*4.f*t*(1.f-t);
            result+=e.grainAmount*.06f*env*gm[c];
        }
        out[3*(y*w+x)+c]=result;
    }
}
// END ELEMENT MATH
