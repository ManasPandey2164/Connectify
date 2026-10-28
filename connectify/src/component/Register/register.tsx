import Loginleft from '../LoginPage/LoginLeft';
import Right from './Right';

export default function Login() {
    return (<div className='flex flex-col-reverse sm:h-screen sm:flex-row bg-blue-950 hidden-scrollbar'>
        <div className='sm:w-3/5 flex flex-col'>
            <Loginleft color1=' text-white' color2='text-slate-100' />
        </div>

        <Right />

    </div>
    )
}   