#include <cstdint>
#if defined(_WIN32)
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif
static int straight(int m) {
    for(int r=12;r>=4;--r) if((m&(31<<(r-4)))==(31<<(r-4))) return r+2;
    return (m&0x100f)==0x100f ? 5 : 0;
}
static int top(int m,int n) {
    int v=0; for(int r=12;r>=0 && n;--r) if(m&(1<<r)){v=(v<<4)|(r+2); --n;} return v;
}
static int rank7(const int *cards) {
    int c[13]={}, s[4]={}, sc[4]={}, m=0;
    for(int i=0;i<7;++i){int r=cards[i]/4,u=cards[i]%4; ++c[r];++sc[u];s[u]|=1<<r;m|=1<<r;}
    for(int u=0;u<4;++u) if(sc[u]>=5){int a=straight(s[u]); if(a) return (8<<20)|a;}
    int q=-1,t=-1,p=-1,p2=-1;
    for(int r=12;r>=0;--r){if(c[r]==4)q=r;else if(c[r]==3&&t<0)t=r;else if(c[r]>=2){if(p<0)p=r;else if(p2<0)p2=r;}}
    if(q>=0)return (7<<20)|((q+2)<<4)|top(m&~(1<<q),1);
    if(t>=0&&p>=0)return (6<<20)|((t+2)<<4)|(p+2);
    for(int u=0;u<4;++u)if(sc[u]>=5)return (5<<20)|top(s[u],5);
    int a=straight(m);if(a)return (4<<20)|a;
    if(t>=0)return (3<<20)|((t+2)<<8)|top(m&~(1<<t),2);
    if(p2>=0)return (2<<20)|((p+2)<<8)|((p2+2)<<4)|top(m&~(1<<p)&~(1<<p2),1);
    if(p>=0)return (1<<20)|((p+2)<<12)|top(m&~(1<<p),3);
    return top(m,5);
}
struct Calc {
    int n,np,board[5],hole[9][2],mask[9],amount[9],deck[52],dn; int64_t count=0; double sum=0;
    void visit(){
        int score[9],a[7];for(int i=0;i<5;++i)a[i]=board[i];
        for(int p=0;p<n;++p){a[5]=hole[p][0];a[6]=hole[p][1];score[p]=rank7(a);}
        for(int p=0;p<np;++p){if(!(mask[p]&1))continue;int best=score[0],ties=1;bool lose=false;
            for(int i=1;i<n;++i)if(mask[p]&(1<<i)){if(score[i]>best){lose=true;break;}if(score[i]==best)++ties;}
            if(!lose)sum+=(double)amount[p]/ties;
        }++count;
    }
    void run(int pos,int start){if(pos==5){visit();return;}for(int i=start;i<=dn-(5-pos);++i){board[pos]=deck[i];run(pos+1,i+1);}}
};
API double exact_payout(int n,const int *hole,int bn,const int *board,int np,const int *masks,const int *amounts){
    if(n<2||n>9||bn<0||bn>5||np<1||np>9)return -1;
    Calc c{};c.n=n;c.np=np;bool used[52]={};
    for(int i=0;i<n*2;++i){int a=hole[i];if(a<0||a>=52||used[a])return -1;used[a]=true;c.hole[i/2][i%2]=a;}
    for(int i=0;i<bn;++i){int a=board[i];if(a<0||a>=52||used[a])return -1;used[a]=true;c.board[i]=a;}
    for(int i=0;i<52;++i)if(!used[i])c.deck[c.dn++]=i;
    for(int i=0;i<np;++i){c.mask[i]=masks[i];c.amount[i]=amounts[i];}
    c.run(bn,0);return c.count?c.sum/c.count:-1;
}
API int evaluate7(const int *cards){return rank7(cards);}
