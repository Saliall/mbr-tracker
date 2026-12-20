// Build independently against OMPEval revision documented in ALPHA141_PROGRESS.md.
// This generator is not linked into the product.
#include "omp/HandEvaluator.h"
#include <cstdint>
static const omp::HandEvaluator evaluator;
extern "C" void independent_counts(const int* hole, uint32_t* out){
    omp::Hand hands[2]={omp::Hand::empty()+omp::Hand(hole[0])+omp::Hand(hole[1]),omp::Hand::empty()+omp::Hand(hole[2])+omp::Hand(hole[3])};
    int d[48],n=0;
    for(int i=0;i<52;i++) if(i!=hole[0]&&i!=hole[1]&&i!=hole[2]&&i!=hole[3]) d[n++]=i;
    unsigned w=0,t=0;
    for(int a=0;a<44;++a){auto ha=omp::Hand(d[a]);for(int b=a+1;b<45;++b){auto hb=ha+omp::Hand(d[b]);for(int c=b+1;c<46;++c){auto hc=hb+omp::Hand(d[c]);for(int e=c+1;e<47;++e){auto he=hc+omp::Hand(d[e]);for(int f=e+1;f<48;++f){auto board=he+omp::Hand(d[f]);auto x=evaluator.evaluate(hands[0]+board), y=evaluator.evaluate(hands[1]+board);w+=x>y;t+=x==y;}}}}}
    out[0]=w;out[1]=t;
}
