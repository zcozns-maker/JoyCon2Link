from pathlib import Path
import subprocess, time, sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from joycon2link.output.lichii_direct import LichiiDirect
from joycon2link.hub import MotionSample

p = subprocess.Popen([sys.argv[1]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
d = LichiiDirect("Eglantine")
def sample():
    time.sleep(.025)
    p.stdin.write("read\n")
    p.stdin.flush()
    v=list(map(float,p.stdout.readline().split()))
    assert len(v)==56
    return [v[i:i+14] for i in range(0,56,14)]
def send(slot):
    d.send_pad(8 if slot==1 else 1<<17, (.25*slot,0),(-.25*slot,0),(.125*slot,.25*slot),
               MotionSample(accel_g=(0,-1,0),pitch_dps=90,yaw_dps=0,roll_dps=0) if slot==1 else None,slot=slot)
try:
    assert p.stdout.readline().strip()=="ready 22 2 2"
    d.send(0,1<<17,(-.75,0),(0,0,4096),(1000,0,0))
    d.send(1,8,(.75,0),(0,0,-4096),(-1000,0,0))
    time.sleep(.04)
    d.poll(force=True)
    assert d.multi_until>time.monotonic()
    for slot in (1,2,3): send(slot)
    p.stdin.write("rumble\n")
    p.stdin.flush()
    assert p.stdout.readline()
    time.sleep(.02)
    commands=d.take_rumble()
    assert len(commands)==1 and commands[0].side==0 and commands[0].high_amp==.75
    print("PASS left-only vibration",commands)
    a=sample()
    print(a)
    assert a[0][4]>0 and a[0][11]<0
    assert a[1][11]==.25 and a[1][7]==1 and a[1][0]==0
    for slot in (1,2,3):
        assert a[slot][2]==.25*slot and a[slot][9]==-.25*slot
        assert a[slot][6]==.125*slot and a[slot][13]==.25*slot
    d.release_slot(1)
    b=sample()
    assert not any(b[1]) and b[0]==a[0] and b[2:]==a[2:]
    send(1)
    assert sample()==a
    for i in range(8):
        send(2)
        time.sleep(.04)
    c=sample()
    assert c[2]==a[2] and not any(c[0]+c[1]+c[3])
    # Restart the receiver while P1 is offline. No old replies may renew the lease.
    p.stdin.close()
    p.wait(timeout=8)
    d.poll(force=True)
    d.slots["pdp"]=2
    time.sleep(.85)
    p=subprocess.Popen([sys.argv[1]],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
    assert p.stdout.readline().strip()=="ready 22 2 2"
    d.poll(force=True)
    assert not any(sum(sample(), []))
    d.poll(force=True)
    assert d.multi_until>time.monotonic()
    send(2)
    recovered=sample()
    assert recovered[2]==a[2] and not any(recovered[0]+recovered[1]+recovered[3])
    print("PASS receiver restart with only P3 online")
    print("PASS 4 players, triggers, motion, P2 detach/reconnect, isolated timeout")
finally:
    d.close()
    p.stdin.close()
    p.wait(timeout=8)
