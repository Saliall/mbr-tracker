// Audit-only oracle. Standalone exhaustive boards, no product code, tables, or suit symmetry.
#include <algorithm>
#include <array>
#include <vector>
#include <functional>
using A5=std::array<int,5>;
static int straight(const int *r) {
    for(int h=14;h>=5;--h){
        bool yes=true;
        for(int d=0;d<5;d++)yes &= r[h-d==1?14:h-d]>0;
        if(yes)return h;
    } return 0;
}
static int pack(int cat,const A5 &v) {
    int result=cat;
    for(int x:v)result=15*result+x;
    return result;
}
static int best7(const int *cards) {
    int r[15]={}, suits[4][15]={}, cnt[4]={};
    for(int k=0;k<7;++k){const int a=2+cards[k]/4,b=cards[k]%4;r[a]++;suits[b][a]++;cnt[b]++;}
    int flush=-1;
    for(int i=0;i<4;i++)if(cnt[i]>=5)flush=i;
    int a4=0,t=0,p1=0,p2=0;
    for(int a=14;a>=2;a--){
        if(r[a]==4)a4=a;
        if(!t&&r[a]>=3)t=a;
        if(r[a]>=2){ if(!p1)p1=a; else if(!p2)p2=a;}
    }
    auto others=[&](int cat,int skip1,int skip2,int init){
        A5 v{};int n=0;if(init>0)v[n++]=skip1;if(init>1)v[n++]=skip2;
        for(int a=14;a>=2&&n<5;a--)if(r[a]&&a!=skip1&&a!=skip2)v[n++]=a;
        int valid=cat==7?2:cat==3?3:cat==2?3:cat==1?4:5;
        for(int i=valid;i<5;i++)v[i]=0;return pack(cat,v);
    };
    if(flush>=0){int s=straight(suits[flush]);if(s)return pack(8,{s,0,0,0,0});}
    if(a4)return others(7,a4,0,1);
    if(t&&p2)return pack(6,{t,p1==t?p2:p1,0,0,0});
    if(flush>=0){A5 v{};int i=0;for(int a=14;a>=2&&i<5;--a)if(suits[flush][a])v[i++]=a;return pack(5,v);}
    int s=straight(r);if(s)return pack(4,{s,0,0,0,0});
    if(t)return others(3,t,0,1);
    if(p2)return others(2,p1,p2,2);
    if(p1)return others(1,p1,0,1);
    return others(0,0,0,0);
}
#if defined(_WIN32)
#define AUD_PUBLIC extern "C" __declspec(dllexport)
#else
#define AUD_PUBLIC extern "C" __attribute__((visibility("default")))
#endif
AUD_PUBLIC void hu_counts(const int *h, const int *board, int k, long long *out){
    bool used[52]={}; int a[7]={h[0],h[1]}, b[7]={h[2],h[3]};
    for(int j=0;j<4;j++)used[h[j]]=true;
    for(int j=0;j<k;j++){a[j+2]=b[j+2]=board[j];used[board[j]]=true;}
    std::vector<int> free; for(int i=0;i<52;i++)if(!used[i])free.push_back(i);
    std::function<void(int,int)> visit=[&](int n,int start){
        if(n==5){int x=best7(a),y=best7(b);++out[x>y?0:x==y?1:2];return;}
        for(int i=start;i<=int(free.size())-(5-n);i++){a[n+2]=b[n+2]=free[i];visit(n+1,i+1);}
    };
    visit(k,0);
}

