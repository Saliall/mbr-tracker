// Use the unchanged original MBR rank and orbit engine to obtain W/T separately.
#include "../equity.cpp"
extern "C" void mbr_counts(const int* hole, uint32_t* out){
    Calc c{}; c.n=2; c.np=1; c.mask[0]=3; c.amount[0]=1;
    bool used[52]{};
    for(int i=0;i<4;i++){used[hole[i]]=true;c.hole[i/2][i%2]=hole[i];}
    RankState state;
    int active=c.prepare(used);
    if(active)c.orbits(0,0,state,active,1);
    else c.run(0,0,state);
    out[0]=uint32_t(c.shares[1]);out[1]=uint32_t(c.shares[2]);out[2]=uint32_t(c.count);
}
