import type {Role} from '../types'
let role:Role='engineer'
let token=''
export function setIdentity(newRole:Role, bearer=''){role=newRole;token=bearer}
export async function api<T>(path:string, options:RequestInit={}):Promise<T>{
  const headers=new Headers(options.headers)
  if(token) headers.set('Authorization','Bearer '+token)
  else headers.set('X-Demo-Role',role)
  if(options.body && !(options.body instanceof FormData)) headers.set('Content-Type','application/json')
  const result=await fetch((import.meta.env.VITE_API_BASE||'')+'/api/v1'+path,{...options,headers,signal:options.signal||AbortSignal.timeout(120000)})
  if(!result.ok){const data=await result.json().catch(()=>({}));throw new Error(typeof data.detail==='string'?data.detail:'Request failed ('+result.status+')')}
  return result.json() as Promise<T>
}
export const post=<T>(path:string,body:unknown)=>api<T>(path,{method:'POST',body:JSON.stringify(body)})
