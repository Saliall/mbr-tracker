// Independent C++17: exhaustive completions, winner masks. No third-party library or tracker tables.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <random>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
struct Cards { unsigned one=0,two=0,three=0,four=0,suit[4]={};
 void add(int c) {unsigned b=1u<<(c%13);four|=three&b;three|=two&b;two|=one&b;one|=b;suit[c/13]|=b;}
};
unsigned straight[8192], high5[8192],high3[8192],high2[8192];
unsigned hi(unsigned b){return 31-__builtin_clz(b);}
void init(){for(unsigned b=1;b<8192;++b){
 int top=0,n=0; for(int j=12;j>=0;--j) if(b&(1<<j)){if(++n<=5)top|=1<<j;if(n<=3)high3[b]|=1<<j;if(n<=2)high2[b]|=1<<j;} high5[b]=top;
 for(int k=12;k>=4;--k)if((b&(31<<(k-4)))==unsigned(31<<(k-4))){straight[b]=k+1;break;}
 if(!straight[b] && (b&4111)==4111)straight[b]=4;
}}
uint32_t rankof(const Cards& s){ // category 0..8 then sufficient tie breakers for that category.
 const unsigned cat=1<<24; unsigned flush=0;for(auto suit:s.suit)if(__builtin_popcount(suit)>=5){flush=suit;break;}
 if(flush&&straight[flush])return 8*cat+straight[flush];
 if(s.four){unsigned q=hi(s.four);return 7*cat+q*8192+hi(s.one^(1<<q));}
 if(s.three){unsigned t=hi(s.three),r=s.two&~(1<<t);if(r)return 6*cat+t*8192+hi(r);}
 if(flush)return 5*cat+high5[flush];
 if(straight[s.one])return 4*cat+straight[s.one];
 if(s.three){unsigned t=hi(s.three);return 3*cat+t*8192+high2[s.one^(1<<t)];}
 if(s.two){unsigned p=hi(s.two),other=s.two^(1<<p);
  if(other){unsigned q=hi(other);return 2*cat+p*8192+q*16+hi(s.one^(1<<p)^(1<<q));}
  return cat+p*8192+high3[s.one^(1<<p)];}
 return high5[s.one];
}
bool selftest(){
 array<int,9> n={};for(int a=0;a<52;++a)for(int b=0;b<a;++b)for(int c=0;c<b;++c)for(int d=0;d<c;++d)for(int e=0;e<d;++e){
 Cards h; for(int k:{a,b,c,d,e})h.add(k);++n[rankof(h)>>24];}
 if(n!=array<int,9>{1302540,1098240,123552,54912,10200,5108,3744,624,40})return false;
 mt19937 rng(624021);array<int,52> deck;for(int i=0;i<52;++i)deck[i]=i;
 for(int it=0;it<20000;++it){shuffle(deck.begin(),deck.end(),rng);Cards s;for(int j=0;j<7;++j)s.add(deck[j]);uint32_t best=0;
 for(int j=0;j<7;++j)for(int k=0;k<j;++k){Cards f;for(int l=0;l<7;++l)if(l!=j&&l!=k)f.add(deck[l]);best=max(best,rankof(f));}if(best!=rankof(s))return false;}return true;
}
struct Query { int n,k,holes[10][2]; vector<int> free; vector<uint64_t> hist;
 void run(Cards board,int start,int remaining){if(remaining){for(int i=start;i<=int(free.size())-remaining;++i){Cards next=board;next.add(free[i]);run(next,i+1,remaining-1);}return;}
 uint32_t best=0;int mask=0;for(int i=0;i<n;++i){Cards h=board;h.add(holes[i][0]);h.add(holes[i][1]);auto v=rankof(h);
 if(v>best){best=v;mask=(1<<i);}else if(v==best)mask|=(1<<i);}++hist.at(mask);}
};
int main(int argc,char**argv){init();if(argc>1&&string(argv[1])=="--selftest"){bool ok=selftest();cout<<(ok?"PASS":"FAIL")<<" 2598960 five-card categories and 20000 seven-card best-of-21 tests\n";return !ok;}
 for(string line;getline(cin,line);){try{istringstream in(line);Query q{};int dead;if(!(in>>q.n>>q.k>>dead)||q.n<1||q.n>9||(q.k!=0&&q.k!=3&&q.k!=4&&q.k!=5)||dead<0)throw runtime_error("shape");
 uint64_t occupied=0; auto card=[&](){int c;if(!(in>>c)||c<0||c>=52||(occupied>>c&1))throw runtime_error("card");occupied|=1ULL<<c;return c;};
 for(int i=0;i<q.n;i++)for(int j=0;j<2;j++)q.holes[i][j]=card();Cards board;for(int i=0;i<q.k;++i)board.add(card());for(int i=0;i<dead;++i)card();
 string extra;if(in>>extra)throw runtime_error("trailing input");for(int c=0;c<52;++c)if(!(occupied>>c&1))q.free.push_back(c);q.hist.assign(1<<q.n,0);q.run(board,0,5-q.k);
 for(int i=1;i<(1<<q.n);++i)if(q.hist[i])cout<<i<<':'<<q.hist[i]<<' ';cout<<endl;}catch(const exception& e){cout<<"ERROR "<<e.what()<<endl;}}}
