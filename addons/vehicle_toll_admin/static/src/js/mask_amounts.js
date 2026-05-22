var SPMaskBehavior = function (val) {
  return "###.###,##";
};
spOptions = {
  onKeyPress: function (val, e, field, options) {
    field.mask(SPMaskBehavior.apply({}, arguments), { reverse: true });
  },
};

$("#amount").mask(SPMaskBehavior, spOptions);

$("#amount").on("keyup", (event) => {
  let data = ["A", "B", "C"];
  let value = $(event.target).val();
  let num = 0;
  for (number of value) {
    if (number > 0) {
      break;
    }
    if (number == 0) {
      num++;
    }
  }
  value = value.substring(num).replace(",", "");
  if (value.length <= 2) {
    for (const item in value) {
      data.reverse().pop();
      data.reverse().push(value[item]);
    }
    for (const number in data) {
      let index = data.indexOf(data[number]);
      if (isNaN(data[index])) {
        data[index] = 0;
      }
    }
    let str = data.toString();
    let lIndex = str.lastIndexOf(",");
    value = str.substring(0, lIndex) + "" + str.substring(lIndex + 1);
  }
  $(event.target).val(value);
});
