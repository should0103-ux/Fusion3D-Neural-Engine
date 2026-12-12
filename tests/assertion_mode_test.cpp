#include <cassert>
int main(){
#ifdef NDEBUG
 return 1;
#else
 bool active=false;
 assert((active=true));
 return active?0:2;
#endif
}
