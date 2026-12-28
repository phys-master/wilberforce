"""Offline protocol tests only, no real USB device or web UI."""
import os
import pty
import time
import unittest
from unittest.mock import patch
import monitor


class TestMonitor(unittest.TestCase):
    def test_parse(self):
        m = monitor.Monitor()
        m.feed(b'ms,adc,ir_cm_approx,gyro_z_dps\r\n4294967290,310,18.')
        self.assertFalse(m.points)
        m.feed(b'5,nan\r\n44,301,,0\nBAD\n244,302,inf,-1.25\n')
        self.assertEqual([p[:4] for p in m.points], [[0,310,18.5,None],[.05,301,None,0],[.25,302,None,-1.25]])
        self.assertEqual((m.bad,m.gaps),(1,1))
        m.feed(b'1,0,nan,nan\n')
        self.assertEqual((m.resets,len(m.points)),(1,1))

    def test_serial(self):
        master, slave = pty.openpty()
        port = os.ttyname(slave)
        m = monitor.Monitor()
        try:
            with patch.object(monitor, 'ports', return_value=[port]):
                m.connect(port)
                self.assertIsNotNone(m.fd,m.status)
                m.poll()
                self.assertTrue(m.state()['active'],m.status)
                self.assertFalse(m.state()['live'])
                os.write(master,b'500,330,18.50,nan\r\n550,330,18.50,0.00\r\n')
                time.sleep(.05)
                m.poll()
                self.assertTrue(m.state()['live'],m.status)
                self.assertEqual(m.points[-1][:4],[.05,330,18.5,0])
                m.last -= 2
                self.assertFalse(m.state()['live'])
                m.close()
                self.assertFalse(m.state()['active'])
        finally:
            m.close()
            os.close(master)
            os.close(slave)


if __name__ == '__main__':
    unittest.main()
