"""Exercise the actual ASGI endpoint without adding a test HTTP dependency."""
import asyncio
import json
from server.app import create_app
from server.config import Settings
from server.gamepad.base import ControllerState
from server.gamepad.mock_backend import MockBackend
from server.media import MediaController

class Client:
    def __init__(self, app, token='test-token'):
        self.app=app
        self.token=token
        self.incoming=asyncio.Queue()
        self.outgoing=asyncio.Queue()

    async def open(self):
        scope=dict(type='websocket',asgi={'version':'3.0'},scheme='ws',path='/ws',raw_path=b'/ws',
                   query_string=f't={self.token}'.encode(),headers=[],client=('127.0.0.1',1000),server=('localhost',8765),subprotocols=[])
        await self.incoming.put({'type':'websocket.connect'})
        self.task=asyncio.create_task(self.app(scope,self.incoming.get,self.outgoing.put))
        assert (await self.receive())['type']=='websocket.accept'
        return await self.receive()

    async def receive(self):
        return await asyncio.wait_for(self.outgoing.get(),2)

    async def send(self, message):
        await self.incoming.put({'type':'websocket.receive','text':json.dumps(message)})

    async def close(self):
        await self.incoming.put({'type':'websocket.disconnect','code':1000})
        await asyncio.wait_for(self.task,2)

def test_auth_exclusivity_validation_timeout_disconnect():
    async def run():
        backend=MockBackend()
        app=create_app(Settings(),backend,MediaController(True),'test-token')
        async with app.router.lifespan_context(app):
            rejected=Client(app,'wrong')
            assert (await rejected.open())['code']==4401
            await rejected.task
            first=Client(app)
            assert json.loads((await first.open())['text'])['t']=='welcome'
            second=Client(app)
            assert json.loads((await second.open())['text'])['t']=='error'
            assert (await second.receive())['code']==4409
            await second.task
            await first.send({'t':'btn','id':'invalid','d':1})
            assert json.loads((await first.receive())['text'])['t']=='error'
            await first.send({'t':'state','buttons':['A'],'L':[1,0],'RT':1})
            await first.send({'t':'ping','ts':1})
            assert json.loads((await first.receive())['text'])['t']=='pong'
            assert backend.state.buttons=={'A'}
            await asyncio.sleep(.56)
            assert backend.state==ControllerState()
            await first.send({'t':'btn','id':'B','d':1})
            await first.send({'t':'ping','ts':2})
            await first.receive()
            assert backend.state.buttons=={'B'}
            await first.close()
            assert backend.state==ControllerState()
    asyncio.run(run())

def test_takeover_does_not_let_old_disconnect_reset_new_owner():
    async def run():
        backend=MockBackend()
        app=create_app(Settings(allow_takeover=True),backend,MediaController(True),'test-token')
        async with app.router.lifespan_context(app):
            first=Client(app)
            await first.open()
            await first.send({'t':'btn','id':'A','d':1})
            await first.send({'t':'ping','ts':1})
            await first.receive()
            second=Client(app)
            await second.open()
            assert (await first.receive())['code']==4410
            assert backend.state==ControllerState()
            await second.send({'t':'btn','id':'B','d':1})
            await second.send({'t':'ping','ts':2})
            await second.receive()
            await first.close()
            assert backend.state.buttons=={'B'}
            await second.close()
            assert backend.state==ControllerState()
    asyncio.run(run())
