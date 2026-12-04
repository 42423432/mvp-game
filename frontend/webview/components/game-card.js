export const GameCard={
 props:['card','index','selected','assetUrl'],emits:['play'],
 methods:{art(card){return this.assetUrl(card.art||'card_art_'+card.kind);}},
 template:`          <button
            class="hand-card"
            :data-card-uid="card.uid"
            type="button"
            :class="[card.kind, { unplayable: !card.playable, photo: card.art, 'gesture-selected': selected }]"
            :aria-label="card.name + ' 费用 ' + card.cost + ' ' + card.desc"
            :title="card.flavor || card.desc"
            @click="$emit('play', card, $event)"
          >
            <span class="card-order num" aria-hidden="true">{{ index + 1 }}</span><span class="cost num">{{ card.cost }}</span>
            <span class="art" :style="{ backgroundImage: 'url(' + art(card) + ')' }"></span>
            <span class="cname">{{ card.name }}</span>
            <span class="cdesc">{{ card.desc }}</span>
            <span class="ckind">{{ card.kindLabel.slice(0, 1) }}</span>
            <span class="blocked" v-if="!card.playable">能量不足</span>
          </button>`};
