import {FilesetResolver,HandLandmarker} from '@mediapipe/tasks-vision';
let model:HandLandmarker|undefined;
self.onmessage=async(e:MessageEvent)=>{
 const m=e.data;
 try{
  if(m.type==='init'){
   const files=await FilesetResolver.forVisionTasks(m.origin+'/vision/wasm');
   const delegates:('GPU'|'CPU')[]=m.delegate==='CPU'?['CPU']:['GPU','CPU'];
   for(const delegate of delegates){
    try{
     model=await HandLandmarker.createFromOptions(files,{baseOptions:{modelAssetPath:m.origin+'/vision/hand_landmarker.task',delegate},runningMode:'VIDEO',numHands:m.numHands,minHandDetectionConfidence:.6,minHandPresenceConfidence:.6,minTrackingConfidence:.6});
     self.postMessage({type:'ready',delegate});return;
    }catch(error){if(delegate==='CPU')throw error;}
   }
  }else if(m.type==='frame'){
   const bitmap:ImageBitmap=m.bitmap;
   try{
    if(!model)throw new Error('Model not ready');
    const start=performance.now();
    const result=model.detectForVideo(bitmap,m.timestamp);
    self.postMessage({type:'result',result,ms:performance.now()-start});
   }finally{bitmap.close();}
  }
 }catch(error){self.postMessage({type:'error',message:String(error)});}
};
