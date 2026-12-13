import numpy as np
from stream_pcm import Buffer, SIZE, encode

def test_recovery():
    audio = np.random.default_rng(1).integers(-32768,32768,(480*103,2),dtype="<i2")
    packets = list(encode(audio.tobytes(),0,[bytes(SIZE)]*3))
    buf = Buffer()
    out = []
    for i in range(0,len(packets),3):
        for n in (i+2,i,i+1):
            if n % 10 != 1:
                buf.add(packets[n])
        if buf.cursor is not None:
            out.append(buf.read())
    result = np.concatenate(out)
    assert len(result)>43000
    np.testing.assert_array_equal(result,audio[:len(result)]/32768)
    print(len(result), "stereo frames exactly recovered")

if __name__ == "__main__":
    test_recovery()
