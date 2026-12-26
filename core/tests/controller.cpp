#include <ucl/controller.hpp>
#define CHECK(expr) do { if (!(expr)) return __LINE__; } while(false)
int main() {
    using namespace ucl;
    Byte gh[28]{};
    CHECK(!decode_ghlive(nullptr,27));
    CHECK(!decode_ghlive(gh,26));
    gh[1]=0x31;
    gh[5]=255;
    gh[7]=128;
    auto chord=decode_ghlive(gh,28);
    CHECK(chord && chord->buttons==0x1000e && chord->tilt==-1. && chord->whammy==0.);
    gh[1]=0;
    gh[5]=128;
    CHECK(decode_ghlive(gh+1,27)->buttons==0);
    gh[0]=1;
    CHECK(!decode_ghlive(gh,28));
    using namespace std::chrono_literals;
    CHECK(reader(0x057e,0x2066,false,true,true)==Reader::Grip);
    CHECK(reader(0,0,false,true,true)==Reader::Hid);
    CHECK(reader(1,2,false,false,true)==Reader::Sdl);
    CHECK(reader(1,2,true,true,true)==Reader::System);
    CHECK(reader(0x045e,2,false,true,true)==Reader::System);
    CHECK(prefer_reader(1,2,false,true,true,true)==Reader::Sdl);
    CHECK(prefer_reader(1,2,true,true,true,true)==Reader::System);
    CHECK(prefer_reader(0x057e,0x2067,false,true,true,true)==Reader::Grip);
    CHECK(choose_radio(3,2,1,3)==1);
    CHECK(choose_radio(3,2,1,3,0)==0);
    CHECK(choose_radio(1,3,0,3)==-1);
    CHECK(choose_radio(3,1,1,1)==-1);
    CHECK(response_axis(-.5,0,2)==-.25);
    CHECK(response_axis(.1,.2,2)==0.);
    CHECK(classic_action(true,false,false,false)==ClassicAction::Pair);
    CHECK(classic_action(false,true,false,false)==ClassicAction::Dial);
    CHECK(classic_action(false,true,false,true)==ClassicAction::Retry);
    CHECK(classic_action(true,false,false,true)==ClassicAction::Stop);
    CHECK(classic_action(true,true,true,false)==ClassicAction::Stop);
    const Byte packet[] = {0xa1,0x30,1};
    CHECK(classic_input(packet,3)==2 && !classic_input(packet,2));
    CHECK(!classic_input(nullptr,3) && !classic_input(packet,1026));
    for (unsigned mask=0; mask<16; ++mask) {
        for (int preferred=-1; preferred<5; ++preferred) {
            auto slot = vacant_player(mask,preferred,4);
            CHECK(mask==15 ? slot==-1 : slot>=0 && slot<4 && !(mask & (1u<<slot)));
        }
    }
    PeerProfile peer;
    peer.host = AddressBytes{1};
    CHECK(!peer.allows(AddressBytes{2}));
    CHECK(peer.allows(AddressBytes{2},true));
    peer.ignored = true;
    CHECK(!peer.allows(AddressBytes{2},true));
    peer.ignored = false;
    Recovery r;
    auto t = std::chrono::steady_clock::now();
    double rates[] = {30,15,7.5};
    CHECK(!r.timeout(t,peer,7.5,rates,3));
    CHECK(!r.timeout(t+1s,peer,7.5,rates,3));
    CHECK(r.timeout(t+2s,peer,7.5,rates,3)==15);
    CHECK(r.minimum_ms(t+602s)==0);
    CHECK(retry_seconds(8)==15);
    ButtonRoute routes[]={{1,2},{2,1}};
    CHECK(remap(5,routes,2)==6);
    Byte data[64]={1};
    data[53]=0x15;
    CHECK(sony_power(0x54c,0xce6,data,64).percent==55);
    CHECK(!xinput_diagnostic(data,15));
    data[5]=16;
    CHECK(xinput_diagnostic(data,16)->buttons==static_cast<unsigned>(Button::A));
    return 0;
}
