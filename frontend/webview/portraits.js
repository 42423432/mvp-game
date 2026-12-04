// Authored character art lives outside the SVG raster output directory.
export const PLAYER_PORTRAIT = Object.freeze({
  src: '/assets/characters/player_wanderer_v2.png',
  fallback: '/assets/generated/player_hero.png',
  name: '提灯行者',
});

// Both animated rigs and still portraits share the same bounded loading sequence.
export const portraitSource = {
  props: {
    src: {type:String,required:true},
    fallback: {type:String,default:''},
  },
  data() {return {missing:false,fallbackUsed:false};},
  computed: {
    portraitSrc() {return this.fallbackUsed ? this.fallback : this.src;},
  },
  watch: {src:'resetPortrait',fallback:'resetPortrait'},
  methods: {
    resetPortrait() {this.missing=false;this.fallbackUsed=false;},
    portraitError() {
      if (!this.fallbackUsed && this.fallback && this.fallback!==this.src) this.fallbackUsed=true;
      else this.missing=true;
    },
  },
};
