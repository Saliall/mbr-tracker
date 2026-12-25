// Fast second rank path. Raw extraction, pool claims and the direct 21-subset
// referee are independent Stage II code; only this acceleration reuses audit I.
#include "../../audit/math/independent_rank.cpp"
AUD_PUBLIC void multi_counts(int n,const int *hands,const int *board,int k,
                             const int *masks,int np,long long *counts){
    bool used[52]={};
    int a[9][7]={};
    for(int p=0;p<n;p++) {
        for(int i=0;i<2;i++)used[a[p][i]=hands[2*p+i]]=true;
        for(int i=0;i<k;i++)used[a[p][2+i]=board[i]]=true;
    }
    std::function<void(int,int)> go=[&](int pos,int lo){
        if(pos<5){
            for(int i=lo;i<52;i++) if(!used[i]){
                for(int p=0;p<n;p++)a[p][2+pos]=i;
                go(pos+1,i+1);
            }
            return;
        }
        int r[9];for(int p=0;p<n;p++)r[p]=best7(a[p]);
        for(int j=0;j<np;j++){
            if(!(masks[j]&1))continue;
            int tied=0;
            for(int p=0;p<n;p++)if(masks[j]&(1<<p)){
                if(r[p]>r[0]){tied=0;break;}tied+=(r[p]==r[0]);
            }
            counts[j*10+tied]++;
        }
    };go(k,0);
}
