#include <cstdint>
#if defined(_WIN32)
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C" __attribute__((visibility("default")))
#endif
// Rank masks fit in 13 bits. Precompute straight and kicker lookups once.
struct RankLookup {
    int straight[8192]{}, top1[8192]{}, top2[8192]{}, top3[8192]{}, top5[8192]{}, highbit[8192]{};
    RankLookup() {
        for(int m=1;m<8192;++m){
            int packed=0,n=0;
            for(int r=12;r>=0;--r) if(m&(1<<r)){
                packed=(packed<<4)|(r+2);
                if(++n==1){top1[m]=packed;highbit[m]=1<<r;}
                if(n==2)top2[m]=packed;
                if(n==3)top3[m]=packed;
                if(n==5){top5[m]=packed;break;}
            }
            for(int r=12;r>=4;--r) if((m&(31<<(r-4)))==(31<<(r-4))){straight[m]=r+2;break;}
            if(!straight[m]&&(m&0x100f)==0x100f)straight[m]=5;
        }
    }
};
static const RankLookup lookup{};
struct RankState {
    int one=0,two=0,three=0,four=0,suit[4]{};
    void add(int card){
        const int bit=1<<(card/4);
        four|=three&bit;three|=two&bit;two|=one&bit;one|=bit;
        suit[card%4]|=bit;
    }
    int rank()const{
        int flush=0;
        for(int s:suit)if(lookup.top5[s]){if(lookup.straight[s])return (8<<20)|lookup.straight[s];flush=lookup.top5[s];}
        if(four)return (7<<20)|(lookup.top1[four]<<4)|lookup.top1[one&~four];
        if(three){
            const int t=lookup.highbit[three],p=two&~t;
            if(p)return (6<<20)|(lookup.top1[t]<<4)|lookup.top1[p];
        }
        if(flush)return (5<<20)|flush;
        if(lookup.straight[one])return (4<<20)|lookup.straight[one];
        if(three)return (3<<20)|(lookup.top1[three]<<8)|lookup.top2[one&~three];
        if(two){
            const int p=lookup.highbit[two],rest=two&~p;
            if(rest){const int q=lookup.highbit[rest];return (2<<20)|(lookup.top1[p]<<8)|(lookup.top1[q]<<4)|lookup.top1[one&~p&~q];}
            return (1<<20)|(lookup.top1[p]<<12)|lookup.top3[one&~p];
        }
        return lookup.top5[one];
    }
};
static int rank7(const int *cards) {
    RankState s;for(int i=0;i<7;++i)s.add(cards[i]);return s.rank();
}
struct Calc {
    int n,np,board[5],hole[9][2],mask[9],amount[9],deck[52],dn; int64_t count=0, shares[10]{};
    int pairAt[52]{};
    void visit(const RankState &shared,int weight=1){
        int score[9];
        for(int p=0;p<n;++p){RankState state=shared;state.add(hole[p][0]);state.add(hole[p][1]);score[p]=state.rank();}
        for(int p=0;p<np;++p){if(!(mask[p]&1))continue;int best=score[0],ties=1;bool lose=false;
            for(int i=1;i<n;++i)if(mask[p]&(1<<i)){if(score[i]>best){lose=true;break;}if(score[i]==best)++ties;}
            if(!lose)shares[ties]+=int64_t(amount[p])*weight;
        }count+=weight;
    }
    void run(int pos,int start,const RankState &state){if(pos==5){visit(state);return;}for(int i=start;i<=dn-(5-pos);++i){RankState next=state;next.add(deck[i]);run(pos+1,i+1,next);}}
    // Only exchange suits that fix every labelled hand, preflop only.
    int prepare(const bool *used){
        int order[4], k=0, pairs=0, flags[4]{};
        bool assigned[4]{};
        for(int a=0;a<4;++a) if(!assigned[a]){
            order[k++]=a;
            for(int b=a+1;b<4;++b) if(!assigned[b]){
                bool same=true;
                for(int p=0;p<n;++p){
                    int x=0,y=0;
                    for(int c:hole[p]){
                        if(c%4==a)x|=1<<(c/4);
                        if(c%4==b)y|=1<<(c/4);
                    }
                    if(x!=y){same=false;break;}
                }
                if(same){assigned[b]=true;flags[a]=1<<pairs++;order[k++]=b;break;}
            }
        }
        dn=0;
        for(int r=0;r<13;++r)for(int a:order)if(!used[4*r+a]){
            pairAt[dn]=flags[a];deck[dn++]=4*r+a;
        }
        return (1<<pairs)-1;
    }
    void orbits(int pos,int start,const RankState &state,int active,int weight){
        if(pos==5){visit(state,weight);return;}
        for(int i=start;i<=dn-(5-pos);++i){
            RankState next=state;next.add(deck[i]);
            const int bit=active&pairAt[i];
            if(!bit){orbits(pos+1,i+1,next,active,weight);continue;}
            orbits(pos+1,i+2,next,active^bit,weight*2);
            if(pos<4){
                next.add(deck[i+1]);
                orbits(pos+2,i+2,next,active,weight);
            }
            ++i;
        }
    }
};
API double exact_payout(int n,const int *hole,int bn,const int *board,int np,const int *masks,const int *amounts){
    if(n<2||n>9||bn<0||bn>5||np<1||np>9)return -1;
    Calc c{};c.n=n;c.np=np;bool used[52]={};
    for(int i=0;i<n*2;++i){int a=hole[i];if(a<0||a>=52||used[a])return -1;used[a]=true;c.hole[i/2][i%2]=a;}
    for(int i=0;i<bn;++i){int a=board[i];if(a<0||a>=52||used[a])return -1;used[a]=true;c.board[i]=a;}
    for(int i=0;i<52;++i)if(!used[i])c.deck[c.dn++]=i;
    for(int i=0;i<np;++i){c.mask[i]=masks[i];c.amount[i]=amounts[i];}
    RankState state;for(int i=0;i<bn;++i)state.add(board[i]);
    int active=bn==0?c.prepare(used):0;
    if(active)c.orbits(0,0,state,active,1);
    else c.run(bn,0,state);
    double total=0;
    for(int i=1;i<=n;++i)total+=double(c.shares[i])/i;
    return c.count?total/c.count:-1;
}
API int evaluate7(const int *cards){return rank7(cards);}

// Range Lab uses the same ranked-state implementation for 5–7 cards.
API int evaluate_n(int n,const int *cards){
    if(n<5||n>7)return -1;
    RankState state; bool used[52]{};
    for(int i=0;i<n;++i){int c=cards[i]; if(c<0||c>=52||used[c])return -1; used[c]=true;state.add(c);}
    return state.rank();
}

// Aggregate the verified immutable HU preflop table over all compatible
// concrete hero/opponent pairs. No new hand-rank or equity model.
#include <algorithm>
#include <cmath>
API int preflop_range_rank(const uint32_t *records,int count,const double *villain,double *mass,double *value) {
    constexpr int N=1326; constexpr double boards=1712304.;
    int cards[N][2], idx=0;
    for(int a=0;a<52;++a)for(int b=a+1;b<52;++b){cards[idx][0]=a;cards[idx++][1]=b;}
    int maps[24][52], suits[4]={0,1,2,3}, k=0;
    do {for(int c=0;c<52;++c)maps[k][c]=(c&~3)+suits[c&3];++k;} while(std::next_permutation(suits,suits+4));
    for(int i=0;i<N;++i){
        if(!std::isfinite(villain[i])||villain[i]<0||villain[i]>1)return -1;
        mass[i]=value[i]=0.;
    }
    for(int i=0;i<N;++i)for(int j=i+1;j<N;++j){
        if(villain[i]==0&&villain[j]==0)continue;
        int a=cards[i][0],b=cards[i][1],c=cards[j][0],d=cards[j][1];
        if(a==c||a==d||b==c||b==d)continue;
        uint32_t key=1u<<24;bool swapped=false;
        for(auto &m:maps){
            int x=m[a],y=m[b],u=m[c],v=m[d];
            uint32_t l=(std::min(x,y)<<6)|std::max(x,y),r=(std::min(u,v)<<6)|std::max(u,v);
            uint32_t candidate=(std::min(l,r)<<12)|std::max(l,r);
            if(candidate<key){key=candidate;swapped=l>r;}
        }
        int lo=0,hi=count;
        while(lo<hi){int middle=(lo+hi)/2;if(records[3*middle]<key)lo=middle+1;else hi=middle;}
        if(lo==count||records[3*lo]!=key||records[3*lo+1]+records[3*lo+2]>1712304u)return -2;
        double eq=(records[3*lo+1]+records[3*lo+2]/2.)/boards;if(swapped)eq=1-eq;
        mass[i]+=villain[j];value[i]+=villain[j]*eq;
        mass[j]+=villain[i];value[j]+=villain[i]*(1-eq);
    }
    return 0;
}
