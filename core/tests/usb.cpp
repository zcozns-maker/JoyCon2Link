#include <ucl/usb.hpp>
#include <iostream>
#define TEST(x) do { if (!(x)) {std::cerr << #x << '\n'; return 1;} } while(0)
int main() {
    using namespace ucl::usb;
    using namespace std::chrono_literals;
    Stream a(Hand::left), b(Hand::right);
    ucl::Byte report[64]{7,250,0,8};
    Stream::Time t{};
    TEST(a.accept(report,9,t)==Event::input);
    TEST(a.sample()->pressed(ucl::Button::UP));
    TEST(b.accept(report,9,t)==Event::invalid);
    report[0]=8;
    TEST(b.accept(report,9,t+100ms)==Event::input);
    TEST(a.accept(report,9,t+250ms)==Event::expired);
    TEST(!a.sample() && b.sample());
    TEST(b.tick(t+350ms)==Event::expired);
    report[0]=5;
    TEST(a.accept(report,64,t+249ms)==Event::invalid && !a.sample());
    TEST(a.accept(report,63,t+250ms)==Event::invalid);
    TEST(a.accept(report,64,t+250ms)==Event::input && a.sample()->motion);
    a.reset();
    TEST(!a.sample());
    report[0]=7;
    TEST(a.accept(report,9,t)==Event::input && a.sample()->counter==0);
    TEST(a.accept(nullptr,0,t)==Event::invalid);
    report[1]=251;
    TEST(a.accept(report,9,t+2ms)==Event::input);
    report[1]=250;
    TEST(a.accept(report,9,t+1ms)==Event::invalid && a.sample()->counter==1);
    report[1]=252;
    TEST(a.accept(report,9,t+2ms)==Event::input && a.sample()->counter==2);
    try { Connection invalid({Hand::left,"invalid"}); return 1; }
    catch (const std::exception&) {}
}
