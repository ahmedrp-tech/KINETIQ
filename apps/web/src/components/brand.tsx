export function KMark({className=''}:{className?:string}){
 return <span aria-hidden="true" className={'k-mark '+className}><svg viewBox="0 0 28 25" width="25" height="22" fill="currentColor"><path d="M0 0H7.28V11L18.48 0H28L15.4 12L28 25H18.2L7.28 13.5V25H0Z"/></svg></span>;
}
export function Brand(){return <><KMark/><span className="brand-word">KINETIQ</span></>;}
