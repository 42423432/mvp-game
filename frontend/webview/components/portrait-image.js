import {portraitSource} from '../portraits.js';

// Static portrait variant; CharacterRig keeps its own native image ref for animation.
export const PortraitImage = {
  mixins:[portraitSource],
  props:{alt:{type:String,default:''}},
  template:`
    <img v-if="!missing" :src="portraitSrc" :alt="alt" draggable="false" @error="portraitError">
    <span v-else class="portrait-glyph" :title="alt" aria-hidden="true">{{ (alt || '？').slice(0,1) }}</span>`,
};
