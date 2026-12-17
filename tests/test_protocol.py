import asyncio
import importlib.util
from pathlib import Path
import unittest
from PIL import Image

spec = importlib.util.spec_from_file_location('protocol',Path(__file__).parents[1]/'custom_components/mx06_printer/protocol.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

class ProtocolTests(unittest.TestCase):
    def test_font_variants_and_alignment(self):
        for family in ('sans','serif','mono'):
            for bold in (False,True):
                for italic in (False,True):
                    image=p.render_text('Příliš žluťoučký kůň',font_family=family,bold=bold,italic=italic)
                    self.assertIsNotNone(image.getbbox())
        from PIL import ImageChops
        boxes=[ImageChops.invert(p.render_text('ABC',alignment=a).convert('L')).getbbox()
               for a in ('left','center','right')]
        self.assertLess(boxes[0][0],boxes[1][0])
        self.assertLess(boxes[1][0],boxes[2][0])

    def test_spacing_and_feed_limits(self):
        self.assertGreater(p.render_text('A\nB',line_spacing=20).height,p.render_text('A\nB',line_spacing=0).height)
        image=Image.new('1',(384,1),1)
        self.assertEqual(len(p.make_job(image,feed_rows=128))-len(p.make_job(image,feed_rows=0)),128*56)
        for kwargs in ({'font_family':'../../bad'},{'margin':100},{'font_size':49},{'alignment':'bad'}):
            with self.assertRaises(ValueError): p.render_text('ABC',**kwargs)
        with self.assertRaises(ValueError): p.make_job(image,feed_rows=257)

    def test_known_packets(self):
        self.assertEqual(p.packet(0xa3,b'\0').hex(),'5178a30001000000ff')
        self.assertEqual(p.packet(0xbe,b'\1').hex(),'5178be0001000107ff')

    def test_raster_bit_order_and_feed(self):
        image = Image.new('1',(384,1),1)
        image.putpixel((0,0),0)
        image.putpixel((7,0),0)
        image.putpixel((8,0),0)
        job = p.make_job(image)
        frames=[]
        while job:
            length=int.from_bytes(job[4:6],'little')
            frames.append((job[2],job[6:6+length]))
            job=job[length+8:]
        raster=[data for op,data in frames if op==0xa2]
        self.assertEqual(raster[0][:3],b'\x81\x01\0')
        self.assertEqual(len(raster),129)
        self.assertTrue(all(row==bytes(48) for row in raster[1:]))
        self.assertIn((0xaf,b'\0\x48'),frames)

    def test_unicode_wrap_and_limits(self):
        short=p.render_text('Příliš žluťoučký kůň')
        long=p.render_text('Příliš žluťoučký kůň ' * 20)
        self.assertEqual(short.width,384)
        self.assertGreater(long.height,short.height)
        self.assertLess(min(short.getdata()),255)
        for text in ('', 'x'*4001, '\n'*200):
            with self.assertRaises(ValueError): p.render_text(text)

class FlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_fragmented_flow_control(self):
        f=p.FlowControl()
        frame=bytes.fromhex('5178ae0101001070ff')
        f.notification(None,frame[:4]); self.assertTrue(f.ready.is_set())
        f.notification(None,frame[4:]); self.assertFalse(f.ready.is_set())
        f.notification(None,bytes.fromhex('5178ae0101000000ff')); self.assertTrue(f.ready.is_set())

    async def test_delivery_pauses_and_preserves_stream(self):
        f=p.FlowControl(); f.ready.clear()
        writes=[]
        async def write(data): writes.append(data)
        task=asyncio.create_task(p.send_job(write,b'hello'*99,f,200))
        await asyncio.sleep(.01)
        self.assertEqual(writes,[])
        f.ready.set(); await task
        self.assertEqual(b''.join(writes),b'hello'*99)
        self.assertTrue(all(len(x)<=200 for x in writes))

if __name__=='__main__': unittest.main()
